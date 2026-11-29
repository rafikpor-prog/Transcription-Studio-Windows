import unittest,tempfile
from pathlib import Path
from privacy import redact,manifest,verify_manifest,verify_source,sha,audit
class PrivacyTest(unittest.TestCase):
    def test_redact(self):
        d={"segments":[{"start":0,"end":1,"text":"Jan jan@example.com 500 000 000 12345678901","speaker":"Jan","automatic_text":"SECRET"}]}
        result=redact(d,["Jan"])
        self.assertNotIn("SECRET",str(result))
        self.assertNotIn("example.com",str(result))
        self.assertNotIn("12345678901",str(result))
        self.assertEqual(result["segments"][0]["speaker"],"G1")
    def test_integrity(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);s=p/"source.wav";s.write_bytes(b"test")
            d={"source_sha256":sha(s)};verify_source(p,d)
            m=manifest(p);self.assertTrue(verify_manifest(p,m)["source.wav"])
            s.write_bytes(b"changed")
            self.assertFalse(verify_manifest(p,m)["source.wav"])
            with self.assertRaises(ValueError):verify_source(p,d)
    def test_audit(self):
        with tempfile.TemporaryDirectory() as t:
            audit(t,"test","project")
            self.assertTrue((Path(t)/"audit.sqlite3").is_file())
