from steeppanel.balancing import compare, median_dispersion, difference_table, histogram, quantiles, rates, scoreboard, summarize
from steeppanel.cups import Blank, Form
from steeppanel.scenarios import card, example
from helpers import RoomTest


def entry(order,delta,index,weight=1,water='hot'):
    return Form.read(card(order,delta,index,water) | {'quality':weight})


class TestBalancing(RoomTest):
    def test_exact_weighted_scores_have_stable_dispersion(self):
        rows = [entry('AB',2,0,25),entry('BA',4,1,25),entry('AB',10,2,0)]
        measure = summarize(rows)['result']
        self.assertEqual(measure['average'],[3,1])
        self.assertEqual(measure['spread'],[1,1])
        self.assertEqual(measure['range'],[2,4])
        self.assertEqual(measure['weighted_total'],150)
        self.assertEqual(measure['forms'],3)
        self.assertEqual(measure['usable'],2)
        self.assertEqual(summarize(reversed(rows))['result'],measure)

    def test_all_masked_temperature_yields_explicit_null_not_fake_zero(self):
        rows = [entry('BA',8,1,0,'cold'),entry('AB',-2,2,1,'hot')]
        table = summarize(rows)
        self.assertEqual(table['result']['average'],[-2,1])
        self.assertEqual(table['water']['cold']['forms'],1)
        self.assertEqual(table['water']['cold']['weight'],0)
        self.assertIsNone(table['water']['cold']['spread'])
        self.assertEqual(table['water']['cold']['range'],[None,None])
        self.assertIsNone(rates(rows[:1])['win_rate'])
        self.assertIsNone(median_dispersion(rows,'cold')['deviation'])

    def test_same_marginals_hide_distribution_of_sequence_and_control_origin(self):
        def dossier(mode):
            raw = example(mode)
            return scoreboard(list(map(Form.read,raw['forms'])),list(map(Blank.read,raw['blanks'])),3)
        a,b = dossier('sequence'),dossier('foreign')
        self.assertEqual(a,b)
        self.assertEqual(a['water']['hot']['average'],[2,1])
        self.assertEqual(a['water']['cold']['average'],[2,1])
        self.assertEqual(a['water']['cold']['spread'],[16,1])
        self.assertEqual(a['presentation'],dict(AB=4,BA=4))
        self.assertEqual(a['blanks']['by_water'],dict(hot=0,cold=1))
        self.assertTrue(compare(a,b)['same_overall'])

    def test_weighted_quantiles_exclude_unusable_extreme(self):
        rows = [entry('AB',-2,0,4),entry('BA',6,1,6),entry('AB',10,2,0)]
        summary = histogram(rows,'hot')
        self.assertEqual(summary['total_weight'],10)
        self.assertEqual(summary['rows'][-1],dict(score=10,weight=0,forms=1))
        view = quantiles(rows,[0,40,50,100],'hot')
        self.assertEqual([item['delta'] for item in view['percentiles']],[-2,-2,6,6])
        self.assertIsNone(quantiles(rows,[50],'cold')['percentiles'][0]['delta'])
        self.assertEqual(median_dispersion(rows,'hot')['median'],6)
        self.assertEqual(median_dispersion(rows,'hot')['deviation'],0)

    def test_different_marginals_report_missing_support_and_actual_shift(self):
        first = summarize([entry('AB',3,1,5),entry('BA',1,2,1,'cold')])
        after = summarize([entry('BA',-1,5)])
        changes = compare(first,after)
        self.assertFalse(changes['same_overall'])
        self.assertEqual(changes['water'][0]['change'],[-4,1])
        self.assertEqual(changes['water'][0]['support'],[1,1])
        self.assertEqual(changes['water'][1]['first'],[1,1])
        self.assertIsNone(changes['water'][1]['last'])
        self.assertIsNone(changes['water'][1]['change'])

    def test_two_cup_means_and_weighted_win_rate_discard_unusable_forms(self):
        forms = [entry('AB',4,1,2),entry('BA',-2,2,1,'cold'),entry('AB',0,3,1),entry('BA',9,5,0)]
        result = difference_table(forms)
        self.assertEqual(result['means'],{'A':[10,1],'B':[23,2]})
        self.assertEqual(result['weights'],dict(hot=3,cold=1))
        split = rates(forms)
        self.assertEqual(split['weight'],4)
        self.assertEqual(split['outcomes'],dict(win=2,tie=1,loss=1))
        self.assertEqual(split['win_rate'],[1,2])
        self.assertEqual(summarize(forms)['result']['average'],[3,2])

    def test_shifted_preference_scale_does_not_change_marginal_difference(self):
        from dataclasses import replace

        forms = [entry('BA',2,0,25,'cold'),entry('AB',2,1,25),entry('BA',2,2,25)]
        before = summarize(forms)
        moved = [replace(form,first=form.first+5,second=form.second+5) for form in forms]
        self.assertEqual(summarize(moved),before)
        self.assertEqual(before['result']['weight'],75)
        self.assertEqual(before['result']['spread'],[0,1])
        self.assertEqual(before['result']['range'],[2,2])
        self.assertEqual(difference_table(moved)['means'],dict(A=[15,1],B=[17,1]))
