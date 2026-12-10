from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from steeppanel.scenarios import demo
from steeppanel.workbench import open_room
from helpers import RoomTest


class TestPacking(RoomTest):
    def setUp(self):
        super().setUp()
        self.available()

    def test_workshop_label_and_granular_ingredient_deduction_match(self):
        job = self.pack()
        self.assertEqual(job['grams'],dict(newleaf=12,peel=4))
        self.assertEqual(job['total'],16)
        self.assertFalse(job['reused'])
        sticker = self.call('/packing/label',dict(name='shop-hot'))
        self.assertIn('shop-hot,orchard,hot,2,newleaf,leaf-11,12\n',sticker['csv'])
        self.assertEqual(sticker['rows'],2)
        balance = self.call('/packing/audit',dict(name='shop-hot'))
        self.assertTrue(balance['correct'])
        self.assertEqual(balance['actual'],job['grams'])

    def test_unchanged_batch_retry_never_consumes_more_material(self):
        lot_scope = ['leaf-11','zest-2']
        start = self.pack(allowed=lot_scope)
        again = self.pack(allowed=lot_scope[::-1]+['zest-2'])
        self.assertEqual(again,start | {'reused':True})
        self.assertEqual(self.call('/pantry/lot',dict(lot='leaf-11'))['taken'],12)
        with self.assertRaisesRegex(ValueError,'other input'):
            self.pack(water='cold',allowed=lot_scope)
        self.assertEqual(self.call('/pantry/lot',dict(lot='leaf-11'))['taken'],12)
        self.assertEqual(self.call('/packing/list')[0]['water'],'hot')

    def test_collection_and_label_checksum_reflect_actual_pouch_bundle(self):
        self.pack()
        printed = self.call('/packing/label',dict(name='shop-hot'))
        report = self.call('/packing/check-label',dict(name='shop-hot',csv_digest=printed['digest'],temperature='cold',pouches=3))
        self.assertEqual(report['issues'],['different brewing temperature','different pouch count'])
        self.assertIsNone(report['collection'])
        ready = self.call('/packing/pickup',dict(name='shop-hot'))
        self.assertEqual(ready['warehouse_pouches'],2)
        first = self.call('/packing/collect',dict(name='shop-hot',recipient='shop'))
        self.assertEqual(self.call('/packing/collect',dict(name='shop-hot',recipient='shop')),first)
        with self.assertRaisesRegex(ValueError,'elsewhere'):
            self.call('/packing/collect',dict(name='shop-hot',recipient='elsewhere'))
        last = self.call('/packing/pickup',dict(name='shop-hot'))
        self.assertEqual((last['warehouse_pouches'],last['left_shop']),(0,2))

    def test_temperature_and_recipe_split_are_taken_from_actual_shift(self):
        self.pack('preorder',count=3,water='cold')
        self.pack('house-hot',blend='house',count=2)
        self.call('/packing/collect',dict(name='preorder',recipient='retail'))
        route = self.call('/packing/turnover',dict(name='orchard'))
        self.assertEqual(route['water']['cold'],dict(closed=3,pending=0))
        self.assertEqual(route['water']['hot']['closed'],0)
        summary = self.call('/packing/day')
        self.assertEqual([(row['water'],row['blend'],row['collected']) for row in summary], [('cold','orchard',3),('hot','house',0)])
        view = self.call('/packing/overlap',dict(first='preorder',last='house-hot'))
        self.assertEqual(view['common'],[dict(lot='zest-2',first=3,last=4)])
        self.assertEqual(self.call('/packing/pickups',dict(recipient='retail'))['pouches'],3)

    def test_concurrent_independent_orders_cannot_overdraw_pantries(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'two-orders.db'
            with open_room(path) as room:
                demo(room)
            def order(name):
                with open_room(path) as room:
                    try:
                        return room('/packing/pack',dict(name=name,blend='orchard',water='cold',count=24))['batch']
                    except ValueError as exc:
                        return str(exc)
            with ThreadPoolExecutor(max_workers=2) as queue:
                outcomes = list(queue.map(order,['left','right']))
            self.assertEqual(len(set(outcomes)&{'left','right'}),1)
            self.assertIn('pantry short for this packing batch',outcomes)
            with open_room(path) as closed:
                stock = closed('/pantry/lot',dict(lot='leaf-11'))
                self.assertEqual(stock['left'],66)
                self.assertEqual(stock['taken'],204)
                self.assertEqual(len(closed('/packing/list')),2)

    def test_restart_retains_batch_and_does_not_charge_again(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'test-room.db'
            with open_room(path) as start:
                initial = demo(start)
            with open_room(path) as opened:
                order = dict(name='small-order',blend='orchard',water='hot',count=2)
                again = opened('/packing/pack',order)
                self.assertTrue(again['reused'])
                self.assertEqual(again['collection'],'shop')
                self.assertEqual(opened('/packing/audit',dict(name='small-order')),initial['audit'])
                self.assertEqual(opened('/pantry/lot',dict(lot='leaf-11')),initial['inventory'])

    def test_unapproved_recipe_stops_at_business_entry_before_moving_stock(self):
        self.call('/blend/register',dict(name='other',formulas=dict(hot={'newleaf':2},cold={'newleaf':5})))
        before = self.call('/pantry/stock')
        with self.assertRaisesRegex(ValueError,'unavailable'):
            self.pack('cold-refused','other','cold',count=4)
        self.assertEqual(self.call('/pantry/stock'),before)
        self.assertEqual(self.call('/packing/list'),[])
        expected = self.call('/packing/preview',dict(blend='house',water='cold',count=4))
        self.assertTrue(expected['ready'])
        self.assertEqual(expected['grams']['oldleaf'],32)
        self.assertEqual(self.call('/pantry/stock'),before)
