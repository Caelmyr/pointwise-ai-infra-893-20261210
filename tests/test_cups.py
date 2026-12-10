from steeppanel.cups import Blank, Form, attendance, blank_register, clean_batch, next_assignment, parse_sheet, roster, to_csv, verify_slips
from steeppanel.scenarios import card, example
from helpers import RoomTest


class TestCups(RoomTest):
    def test_blind_codes_recover_same_difference_for_both_orders(self):
        left = Form.read(card('AB',6,1,'hot'))
        right = Form.read(card('BA',6,1,'hot'))
        self.assertEqual((left.first,left.second),(10,16))
        self.assertEqual((right.first,right.second),(16,10))
        self.assertEqual(left.values(),right.values())
        self.assertEqual(left.delta(),6)
        self.assertEqual(right.delta(),6)
        self.assertEqual(right.json()['order'],'BA')

    def test_unnamed_nested_rows_and_noninteger_scores_are_rejected(self):
        entry = card('AB',2,1,'hot')
        for mutation in [dict(first=True),dict(second=21),dict(quality=-1),dict(water='warm'),
                         dict(order='XX'),dict(person='real name'),dict(material='?')]:
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                Form.read(entry | mutation)
        with self.assertRaisesRegex(ValueError,'object'):
            clean_batch([['form']],Form,100)
        self.assertEqual(Form.read(entry | {'quality':0}).quality,0)
        raw = example()['blanks'][0]
        with self.assertRaisesRegex(ValueError,'trace'):
            Blank.read(raw | {'trace':False})

    def test_identical_duplicate_is_kept_once_and_changed_slip_stops_intake(self):
        raw = example()['forms']
        clean = clean_batch(raw+list(reversed(raw)),Form,300)
        self.assertEqual(len(clean),8)
        self.assertEqual([row.slip for row in clean],sorted({row['slip'] for row in raw}))
        with self.assertRaisesRegex(ValueError,'conflicting form'):
            clean_batch(raw+[raw[0] | {'quality':2}],Form,20)
        with self.assertRaisesRegex(ValueError,'at most 4'):
            clean_batch(raw,Form,4)
        self.assertEqual(clean_batch([],Blank,5),[])

    def test_csv_bom_and_inconsistent_width(self):
        entries = [Form.read(row) for row in example()['forms']]
        sheet = '\ufeff'+to_csv(entries,'flight')
        decoded = parse_sheet(sheet,'flight')
        self.assertEqual(decoded,[form.json() for form in sorted(entries,key=lambda row:row.slip)])
        with self.assertRaisesRegex(ValueError,'wrong width'):
            parse_sheet(sheet.splitlines()[0]+'\nfoo,bar\n','flight')
        with self.assertRaisesRegex(ValueError,'requires integers'):
            parse_sheet(sheet.replace(',10,12,',',no,12,'),'flight')
        with self.assertRaisesRegex(ValueError,'columns'):
            parse_sheet(sheet,'blank')
        self.assertIn('person',sheet.splitlines()[0])

    def test_roster_counts_anon_duplicates_and_zero_weight(self):
        forms = [Form.read(raw) for raw in example()['forms']]
        normalized = [Form.read(forms[0].json() | {'slip':'extra','quality':0}),*forms]
        summary = attendance(normalized)[0]
        self.assertEqual(summary['people'],4)
        self.assertEqual(summary['forms'],9)
        self.assertEqual(summary['unscored'],1)
        self.assertEqual(summary['temperatures'],['cold','hot'])
        detailed = roster(normalized)
        self.assertEqual((detailed[0]['cards'],detailed[0]['active']),(3,2))
        self.assertEqual(detailed[0]['presented'],{'AB':3})

    def test_prep_schedule_is_stable_when_attendees_arrive_out_of_order(self):
        people = ['c','d','a','b','a']
        first = next_assignment(people,['hot','cold'],0,'test')
        self.assertEqual(next_assignment(list(reversed(people)),['hot','cold'],0,'test'),first)
        self.assertEqual(first['water'],dict(hot=dict(AB=2,BA=2),cold=dict(AB=2,BA=2)))
        self.assertEqual(len({row['card'] for row in first['cards']}),8)
        alternate = next_assignment(people,['hot','cold'],1,'test')['cards']
        self.assertEqual([row['card'] for row in alternate],[row['card'] for row in first['cards']])
        self.assertTrue(all(first['cards'][i]['order']!=row['order'] for i,row in enumerate(alternate)))

    def test_blank_observer_register_remains_distinct_from_panel_identity(self):
        forms = [Form.read(row) for row in example()['forms']]
        raw = example('sequence')['blanks']
        cards = [Blank.read(row) for row in raw]
        self.assertEqual(blank_register(cards),[dict(observer='marshal',controls=3,peak=5,water=['cold','hot'])])
        self.assertTrue(verify_slips(forms,cards)['usable_ids'])
        collision = Blank.read(raw[0] | {'slip':forms[0].slip})
        verified = verify_slips(forms,[collision])
        self.assertEqual(verified['shared'],[dict(slip=forms[0].slip,assigned=['Form','Blank'])])
        self.assertFalse(verified['usable_ids'])
