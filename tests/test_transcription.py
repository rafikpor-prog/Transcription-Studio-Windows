import unittest, tempfile, json
from pathlib import Path
from types import SimpleNamespace as N
from transcription import recognize, write_result
class FakeEngine:
    def transcribe(self,*args,**kwargs):
        return iter([N(start=0,end=1,text=" test ",avg_logprob=-1.2,no_speech_prob=.1,words=[N(start=0,end=1,word="test",probability=.5)])]), N(language="pl",language_probability=.9)
class TranscriptTest(unittest.TestCase):
    def test_export(self):
        r=recognize(FakeEngine(),"unused","pl")
        self.assertTrue(r["segments"][0]["review"])
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); write_result(p,r)
            self.assertIn("DO WERYFIKACJI",(p/"transcript.txt").read_text(encoding="utf-8"))
            self.assertEqual(json.loads((p/"transcript.json").read_text(encoding="utf-8")),r)
