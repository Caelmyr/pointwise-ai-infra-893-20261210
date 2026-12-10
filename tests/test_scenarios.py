from random import getstate

from steeppanel.scenarios import check, demo, example, reference, sample, score_span, times, weight_mask
from helpers import RoomTest


class TestScenarios(RoomTest):
    def test_seeded_replay_preserves_masked_and_translated_results(self):
        state = getstate()
        first = check(43,12,81)
        self.assertEqual(first,check(43,12,81))
        self.assertEqual(first['passed'],12)
        self.assertNotEqual(first['cases'],check(43,12,82)['cases'])
        self.assertEqual(state,getstate())
        self.assertGreater(sum(row['masked'] for row in first['cases']),0)
        self.assertEqual(len({row['seed'] for row in first['cases']}),12)

    def test_real_benchmark_traces_allocations_and_elapsed_operations(self):
        run = times(36,3,9)
        self.assertEqual(run['rows'],36)
        self.assertEqual(run['repeat'],3)
        self.assertGreater(run['accepted'],0)
        self.assertGreater(run['peak_bytes'],0)
        self.assertGreater(run['rows_per_second'],0)
        self.assertGreaterEqual(run['p95_ms'],run['p50_ms'])
        with self.assertRaisesRegex(ValueError,'repetitions'):
            times(36,1,9)

    def test_direct_centered_reference_agrees_at_each_water_temperature(self):
        for seed in range(6):
            result = reference(43,seed)
            self.assertEqual([row['group'] for row in result['groups']],['result','hot','cold'])
            self.assertTrue(all(row['matches'] for row in result['groups']),seed)
        single = reference(1,4)
        self.assertTrue(any(row['mean'] is None for row in single['groups']))
        self.assertTrue(all(row['matches'] for row in single['groups']))

    def test_full_mask_and_tail_windows_return_observed_counts(self):
        masked = weight_mask(31,12,1)
        self.assertIsNone(masked['average'])
        self.assertEqual(masked['masked'],31)
        self.assertTrue(masked['equivalent'])
        split = score_span(31,12,7)
        self.assertEqual([row['size'] for row in split['windows']],[7,7,7,7,3])
        self.assertEqual(split['windows'][-1]['first'],28)
        self.assertEqual(split['whole'],split['joined'])
        self.assertTrue(weight_mask(31,12,4)['equivalent'])

    def test_simulated_rooms_preserve_control_source_details(self):
        healthy = example()
        self.assertEqual(set(row['material'] for row in healthy['blanks']),{'leaf-11'})
        first,last = example('sequence'),example('foreign')
        self.assertEqual(len(first['forms']),len(last['forms']))
        self.assertEqual([row['trace'] for row in first['blanks']],[row['trace'] for row in last['blanks']])
        self.assertEqual(first['blanks'][0]['material'],'leaf-11')
        self.assertEqual(last['blanks'][0]['material'],'leaf-10')
        self.assertEqual(len({row.slip for row in sample(39,6)}),39)
        with self.assertRaisesRegex(ValueError,'unknown sample'):
            example('spoiled')

    def test_demo_packs_and_collects_two_sachets_in_real_ledger(self):
        result = demo(self.call)
        self.assertEqual(result['approval']['average'],[2,1])
        self.assertEqual(result['approval']['scope'],['hot','cold'])
        self.assertEqual(result['packed']['count'],2)
        self.assertEqual(result['inventory']['taken'],12)
        self.assertEqual(result['inventory']['left'],258)
        self.assertEqual(result['collection'],'shop')
        self.assertTrue(result['audit']['correct'])
