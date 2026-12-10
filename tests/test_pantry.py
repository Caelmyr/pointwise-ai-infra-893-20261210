from steeppanel.pantry import weigh_out
from helpers import RoomTest


class TestPantry(RoomTest):
    def setUp(self):
        super().setUp()
        self.available()

    def test_pantry_lot_open_balance_does_not_reset_on_duplicate_receipt(self):
        self.pack()
        first = self.call('/pantry/add',dict(lot='leaf-11',material='newleaf',grams=270))
        self.assertEqual((first['initial'],first['taken'],first['left']),(270,12,258))
        with self.assertRaisesRegex(ValueError,'different weight'):
            self.call('/pantry/add',dict(lot='leaf-11',material='newleaf',grams=271))
        after = self.call('/pantry/statement',dict(lot='leaf-11'))
        self.assertEqual(after,first | dict(picks=[dict(batch='shop-hot',grams=12)]))
        self.assertEqual(self.call('/pantry/total')['newleaf'],dict(grams=258,lots=1,taken=12))

    def test_scale_plans_multiple_lots_deterministically_and_detects_shortage(self):
        self.call('/pantry/add',dict(lot='a-first',material='newleaf',grams=5))
        plan = weigh_out(self.call.pantry,dict(newleaf=12,peel=4))
        self.assertEqual(plan['allocations'],[dict(ingredient='newleaf',lot='a-first',grams=5),
                                              dict(ingredient='newleaf',lot='leaf-11',grams=7),
                                              dict(ingredient='peel',lot='zest-2',grams=4)])
        constrained = weigh_out(self.call.pantry,dict(newleaf=12,peel=4),['a-first'])
        self.assertFalse(constrained['ready'])
        self.assertEqual(constrained['short'],[dict(ingredient='newleaf',grams=7),dict(ingredient='peel',grams=4)])
        self.assertEqual(weigh_out(self.call.pantry,{})['allocations'],[])
        self.assertEqual(self.call('/pantry/lot',dict(lot='a-first'))['taken'],0)

    def test_capacity_and_reorder_respect_current_use_per_material(self):
        before = self.call('/pantry/capacity',dict(blend='orchard',water='cold'))
        self.assertEqual(before['pouches'],33)
        self.assertEqual(before['limiting'],['newleaf'])
        self.pack(count=6)
        after = self.call('/pantry/capacity',dict(blend='orchard',water='cold'))
        self.assertEqual(after['pouches'],29)
        missing = self.call('/pantry/reorder',dict(floors=dict(newleaf=250,oldleaf=100,milk=2)))
        self.assertEqual(missing['total'],18)
        self.assertEqual([row['ingredient'] for row in missing['reorder']],['milk','newleaf'])

    def test_reservations_and_pairwise_movements_report_stored_amounts(self):
        self.pack('one',water='hot')
        self.pack('two',water='cold')
        report = self.call('/pantry/reservations',dict(batches=['one','two','one','absent']))
        self.assertEqual(report['orders']['absent'],[])
        self.assertEqual(report['total'],34)
        self.assertEqual(report['lots'][0]['selected_grams'],28)
        drift = self.call('/pantry/discrepancy',dict(first='one',last='two'))
        self.assertEqual([row['delta'] for row in drift['lots']],[4,-2])
        self.assertEqual(self.call('/pantry/usage',dict(ingredient='newleaf'))['lots'][0]['latest'],'two')

    def test_low_lots_distinguish_exhausted_from_small_remainders(self):
        self.call('/pantry/add',dict(lot='small-tea',material='newleaf',grams=6))
        self.call('/pantry/add',dict(lot='tiny-peel',material='peel',grams=3))
        self.pack('one',count=1,allowed=['small-tea','tiny-peel'])
        monitor = self.call('/pantry/low-lots',dict(cutoff=1))
        self.assertEqual(monitor['empty'],['small-tea'])
        self.assertEqual(monitor['stranded'],['tiny-peel'])
        self.assertEqual(monitor['grams'],1)
        self.assertEqual(self.call('/pantry/statement',dict(lot='tiny-peel'))['left'],1)

    def test_shortage_stops_real_packing_without_leaking_grams_or_receipt(self):
        base = self.call('/pantry/stock')
        with self.assertRaisesRegex(ValueError,'pantry short'):
            self.pack('large',count=100)
        self.assertEqual(self.call('/pantry/stock'),base)
        self.assertEqual(self.call('/packing/list'),[])
        with self.assertRaisesRegex(ValueError,'unknown packing'):
            self.call('/packing/read',dict(name='large'))
        with self.assertRaisesRegex(ValueError,'unknown pantry lot'):
            self.pack(allowed=['missing'])
