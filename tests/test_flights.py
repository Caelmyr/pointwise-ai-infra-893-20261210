from steeppanel.cups import Blank, Form, to_csv
from steeppanel.scenarios import example
from helpers import RoomTest


class TestFlights(RoomTest):
    def test_identical_reorder_does_not_replace_flight_evidence(self):
        first = self.flight()
        raw = example()
        raw['forms'].reverse()
        raw['blanks'].reverse()
        latest = self.call('/flight/submit',dict(name='check',trial='orchard',**raw))
        self.assertEqual(latest,first | dict(created=False))
        self.assertEqual(len(self.call('/flight/list',dict(trial='orchard'))),1)
        self.assertEqual(self.call('/flight/dossier',dict(name='check'))['digest'],first['digest'])
        self.assertEqual(len(first['digest']),64)

    def test_failed_same_label_update_preserves_original_forms(self):
        original = self.flight(mode='sequence')
        with self.assertRaisesRegex(ValueError,'different source evidence'):
            self.flight(mode='foreign')
        record = self.call('/flight/form',dict(name='check',form='cold-blank',kind='blank'))
        self.assertEqual(record['record']['material'],'leaf-11')
        self.assertEqual(record['record']['trace'],5)
        self.assertEqual(record['digest'],original['digest'])
        with self.assertRaisesRegex(ValueError,'missing'):
            self.call('/flight/form',dict(name='check',form='case',kind='blank'))

    def test_csv_import_and_export_select_independent_lot_rows(self):
        data = example('foreign')
        forms = to_csv(map(Form.read,data['forms']),'flight')
        blanks = to_csv(map(Blank.read,data['blanks']),'blank')
        saved = self.call('/flight/import',dict(name='from-csv',trial='orchard',cards=forms,checks=blanks))
        raw = self.call('/flight/csv',dict(name='from-csv',kind='blank',water='cold',material='leaf-10'))
        self.assertEqual(raw['rows'],1)
        self.assertIn('cold-blank,sip-1,leaf-10,cold,marshal,5',raw['csv'])
        missing = self.call('/flight/csv',dict(name='from-csv',kind='blank',water='cold',material='leaf-11'))
        self.assertEqual(missing['rows'],1)
        self.assertIn('cold-recheck,sip-1,leaf-11,cold,marshal,1',missing['csv'])
        self.assertEqual(self.call('/flight/lots',dict(name='from-csv'))['digest'],saved['digest'])

    def test_dossiers_offer_raw_session_witnesses_and_comparable_marginal(self):
        a,b = self.flight('a','sequence'),self.flight('b','foreign')
        self.assertNotEqual(a['digest'],b['digest'])
        comparison = self.call('/flight/compare',dict(first='a',second='b'))
        self.assertTrue(comparison['same_overall'])
        self.assertEqual([row['change'] for row in comparison['water']],[[0,1],[0,1]])
        center = self.call('/flight/session',dict(name='a',session='sip-1',limit=2))
        self.assertEqual(center['forms'],8)
        self.assertEqual(len(center['panel']),2)
        self.assertEqual(center['control_count'],3)
        self.assertEqual(self.call('/flight/session',dict(name='b',session='absent'))['panel'],[])

    def test_duplicate_reports_keep_tasting_cards_apart_from_blank_controls(self):
        self.flight('a','sequence')
        self.flight('b','foreign')
        before,after = self.call('/flight/overlap',dict(first='a',last='b'))['overlap']
        self.assertEqual(before['kind'],'flight')
        self.assertEqual(before['different'],['cold-0001','cold-0002'])
        self.assertEqual(len(before['exact']),6)
        self.assertEqual(after['kind'],'blank')
        self.assertEqual(after['different'],['cold-blank'])
        self.assertEqual(after['exact'],['cold-recheck','hot-blank'])

    def test_persistent_notes_bind_scope_and_page_by_db_position(self):
        record = self.flight()
        first = self.call('/flight/note',dict(flight='check',cue='prep',author='chef',text='check vessels'))
        other = self.call('/flight/note',dict(flight='check',cue='temp',author='chef',text='refill ice'))
        self.assertEqual(first['digest'],record['digest'])
        self.assertGreater(other['position'],first['position'])
        page = self.call('/flight/notes',dict(flight='check',cursor=first['position']))
        self.assertEqual([note['text'] for note in page['notes']],['refill ice'])
        with self.assertRaisesRegex(ValueError,'different text'):
            self.call('/flight/note',dict(flight='check',cue='prep',author='chef',text='replace evidence'))
        author = self.call('/flight/contributors',dict(flight='check'))[0]
        self.assertEqual(author['notes'],2)
        self.assertEqual(author['last'],page['cursor'])

    def test_empty_and_all_masked_submissions_have_distinct_results(self):
        raw = example()
        with self.assertRaisesRegex(ValueError,'requires at least one'):
            self.call('/flight/submit',dict(name='empty',trial='orchard',forms=[],blanks=[]))
        forms = [row | {'quality':0} for row in raw['forms']]
        self.call('/flight/submit',dict(name='masked',trial='orchard',forms=forms,blanks=[]))
        evidence = self.call('/flight/dossier',dict(name='masked'))
        self.assertEqual(evidence['score']['result']['forms'],8)
        self.assertIsNone(evidence['score']['result']['average'])
        self.assertEqual(evidence['score']['blanks']['rows'],0)
        self.assertEqual(evidence['sessions'][0]['unscored'],8)
        self.assertEqual(evidence['control_observers'],[])
