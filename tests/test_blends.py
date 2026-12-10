from steeppanel.blends import Blend, check_scale, composition, quote_set, strength_envelope, yield_sheet
from steeppanel.scenarios import example, formulas, load
from helpers import RoomTest


class TestBlends(RoomTest):
    def test_blend_requires_both_temperatures_and_positive_doses(self):
        normal = formulas()[0]
        for payload in [{'hot':{'newleaf':2}}, {'hot':{'newleaf':0},'cold':{'peel':6}},
                        {'hot':{'bad/name':2},'cold':{'peel':4}}, {'hot':{'peel':4},'cold':{}}]:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                Blend.read(normal | {'formulas':payload})
        valid = Blend.read(normal)
        with self.assertRaises(ValueError):
            valid.grams('hot',0)
        with self.assertRaises(ValueError):
            valid.grams('warm',1)
        self.assertEqual(valid.grams('cold',2),dict(newleaf=16,peel=2))

    def test_production_cards_and_fractional_composition_report(self):
        product = Blend.read(formulas()[0])
        base = product.card('hot')
        self.assertEqual(base['csv'],'ingredient,grams_per_pouch\nnewleaf,6\npeel,2\n')
        mix = composition(product,'cold')
        self.assertEqual(mix['grams'],9)
        self.assertEqual(mix['mix'][0]['share'],[8,9])
        grid = strength_envelope(product)
        self.assertEqual(grid['shared'],['newleaf','peel'])
        self.assertEqual(grid['overlap'][0],dict(material='newleaf',hot=6,cold=8))

    def test_approval_is_bound_to_immutable_selected_flight(self):
        load(self.call)
        saved = self.flight()
        approval = self.approve()
        self.assertEqual(approval['digest'],saved['digest'])
        self.assertEqual(approval['scope'],['hot','cold'])
        self.assertEqual(approval,self.approve())
        self.flight('other','foreign')
        with self.assertRaisesRegex(ValueError,'other evidence'):
            self.approve('other')
        self.assertEqual(self.call('/blend/approval',dict(name='orchard')),approval)
        self.assertEqual(self.call('/blend/approval',dict(name='house'))['prior'],'house-current')

    def test_different_trial_or_no_positive_support_cannot_approve(self):
        load(self.call)
        self.flight('house-tasting',trial='house')
        with self.assertRaisesRegex(ValueError,'different blend'):
            self.approve('house-tasting')
        raw = example()
        raw['forms'] = [row | {'quality':0} for row in raw['forms']]
        self.call('/flight/submit',dict(name='empty',trial='orchard',**raw))
        with self.assertRaisesRegex(ValueError,'not have enough'):
            self.approve('empty')
        self.assertIsNone(self.call('/blend/approval',dict(name='orchard')))
        self.assertEqual(len(self.call('/blend/list')),2)

    def test_tail_trays_and_house_substitution_use_actual_grams(self):
        revised,house = map(Blend.read,formulas())
        volume = yield_sheet(revised,'hot',11,5)
        self.assertEqual((volume['full_trays'],volume['last_tray']),(2,1))
        self.assertEqual(volume['mix_total'],dict(newleaf=66,peel=22))
        self.assertEqual(volume['tail'],dict(newleaf=6,peel=2))
        change = quote_set(house,revised,12)
        self.assertEqual(change['pairs'],12)
        self.assertEqual(change['new']['newleaf'],168)
        self.assertEqual(change['old']['oldleaf'],168)
        self.assertEqual(change['gram_change'],0)

    def test_scale_allows_small_variation_and_flags_foreign_ingredient(self):
        product = Blend.read(formulas()[0])
        proper = check_scale(product,'hot',dict(newleaf=7,peel=1),1)
        self.assertTrue(proper['acceptable'])
        self.assertEqual(proper['actual'],8)
        self.assertEqual([line['delta'] for line in proper['amounts']],[1,-1])
        wrong = check_scale(product,'hot',dict(newleaf=6,peel=2,oldleaf=1),2)
        self.assertFalse(wrong['acceptable'])
        self.assertEqual([row['ingredient'] for row in wrong['amounts'] if not row['ok']],['oldleaf'])
