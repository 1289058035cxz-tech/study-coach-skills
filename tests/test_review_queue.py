import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/semester-study-coach/scripts'
sys.path.insert(0, str(SCRIPTS))
from review_queue import plan, queue
sys.path.pop(0)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.day = date(2026, 2, 27)
        self.t = dict(id='x', next_check='check', last_checked_on=str(self.day), evidence=['keep'])
        self.p = dict(subject_id='course', topics=[self.t])

    def test_intervals(self):
        for result, days in [('miss',1), ('reference',1), ('prompt',2), ('uncertain',2),
                             ('independent',3), ('delayed',7), ('transfer',14), ('retained',30)]:
            self.setUp()
            plan(self.p, 'x', result, 's:1', self.day)
            self.assertEqual(self.t['review_due'], str(self.day + timedelta(days=days)))

    def test_legacy_and_paused(self):
        self.p['topics'].extend([dict(id='y', review_paused=True, review_due='2025-01-01'),
                                 dict(id='z', review_due=str(self.day)), dict(id='a', review_due='2027-01-01')])
        self.assertEqual([[r['id'] for r in v] for v in queue(self.p, self.day).values()], [['z'],['x'],['a']])
        with self.assertRaises(ValueError):
            plan(self.p, 'y', 'miss', 's:1', self.day)

    def test_exam(self):
        plan(self.p, 'x', 'transfer', 's:1', self.day, date(2026,3,3))
        self.assertEqual(self.t['review_due'], '2026-03-02')

    def test_same_day(self):
        plan(self.p, 'x', 'miss', 's:1', self.day)
        plan(self.p, 'x', 'independent', 's:2', self.day)
        self.assertEqual(self.t['review_due'], '2026-02-28')

    def test_bad_input(self):
        for key, day in [('unknown',self.day), ('x',date(2026,3,2))]:
            with self.assertRaises(ValueError):
                plan(self.p, key, 'miss', 's:1', day)

    def test_cli_preview_apply_and_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / 'subjects/course/profile.json'
            path.parent.mkdir(parents=True)
            self.t['last_checked_on'] = str(datetime.now(timezone.utc).date())
            path.write_text(json.dumps(self.p), encoding='utf-8')
            (root/'subjects.json').write_text('{"subjects":[{"id":"course","name":"test"}]}', encoding='utf-8')
            (root/'semester.json').write_text('{"timezone":"UTC"}', encoding='utf-8')
            cmd = [sys.executable,'-B',str(SCRIPTS/'review_queue.py'),'test','--state-dir',folder,
                   '--topic','x','--result','prompt','--event','s:1']
            subprocess.check_output(cmd)
            self.assertEqual(json.loads(path.read_bytes()), self.p)
            subprocess.check_output(cmd + ['--apply'])
            saved = path.read_bytes()
            t = json.loads(saved)['topics'][0]
            self.assertEqual(t['evidence'], ['keep'])
            self.assertIn('review_due', t)
            subprocess.check_output(cmd + ['--apply'])
            self.assertEqual(path.read_bytes(), saved)
