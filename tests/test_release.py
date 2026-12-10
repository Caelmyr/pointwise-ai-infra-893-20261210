from pathlib import Path
from tempfile import TemporaryDirectory

from steeppanel.scenarios import card, load
from steeppanel.workbench import open_room
from helpers import RoomTest


def flight_payload(venue):
    if venue not in ('alpha', 'beta'):
        raise ValueError('unknown venue')
    session = 'sip-A' if venue == 'alpha' else 'sip-B'
    cold = [6, 6, -2, -2] if venue == 'alpha' else [6, -2, 6, -2]
    forms = []
    index = 0
    for order, delta in zip(('AB', 'AB', 'BA', 'BA'), [2, 2, 2, 2]):
        forms.append(card(order, delta, index, 'hot', session))
        index += 1
    for order, delta in zip(('AB', 'AB', 'BA', 'BA'), cold):
        forms.append(card(order, delta, index, 'cold', session))
        index += 1
    alarm_lot = 'leaf-11' if venue == 'alpha' else 'leaf-10'
    blanks = [
        dict(slip='cold-blank', session=session, material=alarm_lot, water='cold',
             observer='marshal', trace=5),
        dict(slip='cold-recheck', session=session, material='leaf-11', water='cold',
             observer='marshal', trace=1),
        dict(slip='hot-blank', session=session, material='leaf-11', water='hot',
             observer='marshal', trace=0),
    ]
    return dict(forms=forms, blanks=blanks)


class ReleaseTest(RoomTest):
    def setUp(self):
        super().setUp()
        load(self.call)
        self.alpha = self.call('/flight/submit',
                               dict(name='alpha-flight', trial='orchard', **flight_payload('alpha')))
        self.beta = self.call('/flight/submit',
                              dict(name='beta-flight', trial='orchard', **flight_payload('beta')))

    def verdict(self, flight, session):
        report = self.call('/flight/lot-evidence', dict(name=flight, lot='leaf-11'))
        panel = next(item for item in report['sessions'] if item['session'] == session)
        return {row['water']: row for row in panel['waters']}

    def test_identical_boards_lead_to_different_scoped_verdicts(self):
        compare = self.call('/flight/compare', dict(first='alpha-flight', second='beta-flight'))
        self.assertTrue(compare['same_overall'])
        for row in compare['water']:
            self.assertEqual(row['change'], [0, 1])
        alpha, beta = self.verdict('alpha-flight', 'sip-A'), self.verdict('beta-flight', 'sip-B')
        self.assertTrue(alpha['hot']['supported'])
        self.assertTrue(beta['hot']['supported'])
        self.assertFalse(alpha['cold']['supported'])
        self.assertTrue(beta['cold']['supported'])
        cold_reasons = ' '.join(alpha['cold']['reasons'])
        self.assertIn('position is confounded', cold_reasons)
        self.assertIn('over-limit palate control', cold_reasons)
        self.assertEqual(alpha['cold']['controls']['above_limit'][0]['slip'], 'cold-blank')
        self.assertEqual(beta['cold']['controls']['above_limit'], [])
        self.assertEqual(beta['cold']['controls']['foreign_lots'], ['leaf-10'])
        self.assertEqual(beta['cold']['controls']['clean'][0]['slip'], 'cold-recheck')

    def test_scope_and_foreign_controls_are_reported_flight_wide(self):
        blocked = self.call('/flight/lot-evidence', dict(name='alpha-flight', lot='leaf-11'))
        self.assertEqual(blocked['scope'], ['hot'])
        self.assertEqual(blocked['unsupported'][0]['water'], 'cold')
        self.assertEqual(blocked['foreign_control_lots'], [])
        opened = self.call('/flight/lot-evidence', dict(name='beta-flight', lot='leaf-11'))
        self.assertEqual(opened['scope'], ['hot', 'cold'])
        self.assertEqual(opened['unsupported'], [])
        self.assertEqual(opened['foreign_control_lots'], ['leaf-10'])
        foreign = self.call('/flight/lot-evidence', dict(name='beta-flight', lot='leaf-10'))
        self.assertEqual(foreign['scope'], [])

    def test_raw_cards_and_controls_remain_exportable_with_original_identity(self):
        sample = self.call('/flight/session', dict(name='alpha-flight', session='sip-A'))
        self.assertEqual(sample['forms'], 8)
        self.assertEqual(sample['control_count'], 3)
        export = self.call('/flight/csv',
                           dict(name='beta-flight', kind='blank', water='cold', material='leaf-10'))
        self.assertIn('cold-blank,sip-B,leaf-10,cold,marshal,5', export['csv'])
        overlap = self.call('/flight/overlap', dict(first='alpha-flight', last='beta-flight'))
        kinds = {pair['kind']: pair for pair in overlap['overlap']}
        self.assertIn('cold-blank', kinds['blank']['different'])
        self.assertEqual(len(kinds['blank']['different']), 3)
        self.assertEqual(len(kinds['flight']['different']), 8)
        self.assertEqual(kinds['flight']['exact'], [])

    def test_repeated_submission_keeps_evidence_but_changed_content_is_rejected(self):
        again = self.call('/flight/submit',
                          dict(name='alpha-flight', trial='orchard', **flight_payload('alpha')))
        self.assertFalse(again['created'])
        self.assertEqual(again['digest'], self.alpha['digest'])
        with self.assertRaisesRegex(ValueError, 'different source evidence'):
            self.call('/flight/submit',
                      dict(name='alpha-flight', trial='orchard', **flight_payload('beta')))

    def test_release_publish_is_idempotent_and_rejects_other_evidence(self):
        first = self.call('/release/publish',
                          dict(blend='orchard', flight='alpha-flight', lot='leaf-11'))
        self.assertEqual(first['scope'], ['hot'])
        repeat = self.call('/release/publish',
                           dict(blend='orchard', flight='alpha-flight', lot='leaf-11'))
        self.assertFalse(repeat.pop('created'))
        self.assertEqual(first.pop('created'), True)
        self.assertEqual(repeat, first)
        with self.assertRaisesRegex(ValueError, 'other flight evidence'):
            self.call('/release/publish',
                      dict(blend='orchard', flight='beta-flight', lot='leaf-11'))

    def test_gate_allows_supported_hot_but_refuses_unsupported_cold_candidate(self):
        self.call('/blend/approve', dict(name='orchard', flight='alpha-flight'))
        self.call('/release/publish',
                  dict(blend='orchard', flight='alpha-flight', lot='leaf-11'))
        hot = self.call('/packing/pack',
                        dict(name='candidate-hot', blend='orchard', water='hot', count=2))
        self.assertEqual(hot['grams'], dict(newleaf=12, peel=4))
        self.assertEqual(hot['release']['scope'], ['hot'])
        with self.assertRaisesRegex(ValueError, 'no supported evidence'):
            self.call('/packing/pack',
                      dict(name='candidate-cold', blend='orchard', water='cold', count=2))
        self.assertEqual(self.call('/pantry/lot', dict(lot='leaf-11'))['taken'], 12)
        self.assertEqual([row['batch'] for row in self.call('/packing/list')], ['candidate-hot'])

    def test_legacy_prior_recipe_without_release_keeps_both_temperatures(self):
        hot = self.call('/packing/pack',
                        dict(name='legacy-hot', blend='house', water='hot', count=2))
        cold = self.call('/packing/pack',
                         dict(name='legacy-cold', blend='house', water='cold', count=2))
        self.assertIsNone(hot['release'])
        self.assertIsNone(cold['release'])
        self.assertEqual(self.call('/release/list'), [])

    def test_gift_box_requires_same_blend_and_supported_cold_scope(self):
        self.call('/blend/approve', dict(name='orchard', flight='alpha-flight'))
        self.call('/release/publish',
                  dict(blend='orchard', flight='alpha-flight', lot='leaf-11'))
        self.call('/packing/pack',
                  dict(name='alpha-hot', blend='orchard', water='hot', count=4))
        with self.assertRaisesRegex(ValueError, 'no supported evidence'):
            self.call('/packing/pack',
                      dict(name='alpha-cold', blend='orchard', water='cold', count=4))
        cold = self.call('/packing/pack',
                         dict(name='legacy-cold-2', blend='house', water='cold', count=4))
        self.assertEqual(cold['blend'], 'house')
        with self.assertRaisesRegex(ValueError, 'one blend'):
            self.call('/gift/assemble',
                      dict(name='mixed-refused', blend='orchard', hot_batch='alpha-hot',
                           cold_batch='legacy-cold-2', count=2))
        with self.assertRaisesRegex(ValueError, 'unknown packing batch'):
            self.call('/gift/assemble',
                      dict(name='missing-refused', blend='orchard', hot_batch='alpha-hot',
                           cold_batch='never-packed', count=2))
        self.assertEqual(self.call('/gift/list'), [])

    def test_supported_cold_flight_allows_boxes_and_reconciles_pouches_and_grams(self):
        self.call('/blend/approve', dict(name='orchard', flight='beta-flight'))
        self.call('/release/publish',
                  dict(blend='orchard', flight='beta-flight', lot='leaf-11'))
        self.call('/packing/pack', dict(name='box-hot', blend='orchard', water='hot', count=2))
        self.call('/packing/pack', dict(name='box-cold', blend='orchard', water='cold', count=2))
        order = self.call('/gift/assemble',
                          dict(name='paired-boxes', blend='orchard', hot_batch='box-hot',
                               cold_batch='box-cold', count=2))
        self.assertFalse(order['reused'])
        self.assertEqual(order['count'], 2)
        self.assertTrue(self.call('/gift/assemble',
                                  dict(name='paired-boxes', blend='orchard', hot_batch='box-hot',
                                       cold_batch='box-cold', count=2))['reused'])
        with self.assertRaisesRegex(ValueError, 'not enough weighed pouches'):
            self.call('/gift/assemble',
                      dict(name='overcommitted', blend='orchard', hot_batch='box-hot',
                           cold_batch='box-cold', count=1))
        self.call('/packing/pack', dict(name='solo-hot', blend='orchard', water='hot', count=3))
        self.call('/gift/deliver', dict(name='paired-boxes', recipient='counter'))
        account = self.call('/gift/reconcile', dict(blend='orchard'))
        self.assertEqual(account['gift_boxes'], 2)
        self.assertEqual(account['pouches_in_gift_boxes'], dict(hot=2, cold=2))
        self.assertEqual(account['standalone'],
                         [dict(blend='orchard', water='hot', standalone_pouches=3)])
        self.assertEqual(account['actual_material_grams'],
                         dict(newleaf=6 * 2 + 8 * 2 + 6 * 3, peel=2 * 2 + 1 * 2 + 2 * 3))
        self.assertEqual(account['orders'], ['paired-boxes'])

    def test_gate_and_boxes_survive_restart_and_retry_without_double_debit(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'station.db'
            with open_room(path) as room:
                load(room)
                room('/flight/submit', dict(name='alpha-flight', trial='orchard',
                                            **flight_payload('alpha')))
                room('/blend/approve', dict(name='orchard', flight='alpha-flight'))
                room('/release/publish',
                     dict(blend='orchard', flight='alpha-flight', lot='leaf-11'))
                first = room('/packing/pack',
                             dict(name='candidate-hot', blend='orchard', water='hot', count=2))
            with open_room(path) as reopened:
                again = reopened('/packing/pack',
                                 dict(name='candidate-hot', blend='orchard', water='hot', count=2))
                self.assertTrue(again['reused'])
                self.assertEqual(reopened('/pantry/lot', dict(lot='leaf-11'))['taken'], 12)
                self.assertEqual(reopened('/release/read', dict(blend='orchard'))['scope'], ['hot'])
                with self.assertRaisesRegex(ValueError, 'no supported evidence'):
                    reopened('/packing/pack',
                             dict(name='candidate-cold', blend='orchard', water='cold', count=2))
                self.assertEqual(reopened('/packing/audit', dict(name='candidate-hot'))['correct'], True)
                self.assertEqual(first['grams'], again['grams'])
