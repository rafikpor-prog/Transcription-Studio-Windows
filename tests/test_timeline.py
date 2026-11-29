import unittest, tempfile, json
from pathlib import Path
from types import SimpleNamespace as N
from timeline import windows, absolute_rows, atomic_json
class TimelineTest(unittest.TestCase):
    def test_windows(self):
        self.assertEqual(list(windows(250,120,3)),[(0,0,120,0,123),(1,120,240,117,243),(2,240,250,237,250)])
    def test_offsets(self):
        s=N(start=2,end=4,text=" test ",words=[N(start=2,end=3,word="test",probability=.8)],avg_logprob=-.2,no_speech_prob=.1,compression_ratio=1)
        self.assertEqual(absolute_rows([s],117,120,240)[0]["words"][0]["start"],119)
        self.assertEqual(absolute_rows([s],117,0,120),[])
    def test_atomic(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"checkpoint.json"; atomic_json(p,{"x":1}); atomic_json(p,{"x":2})
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")),{"x":2})
            self.assertFalse(p.with_suffix(".tmp").exists())
