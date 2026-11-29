import unittest,tempfile,json,hashlib
from pathlib import Path
from exports import export,rows_for
class ExportTest(unittest.TestCase):
    def test_formats(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);source=p/"source.wav";source.write_bytes(b"synthetic")
            d={"source_sha256":hashlib.sha256(b"synthetic").hexdigest(),"segments":[{"start":1,"end":2,"text":"Zażółć <tekst>","speaker":"G1","review":True}]}
            for fmt in ("docx","pdf","xlsx","html","srt","vtt","txt","csv","json"):
                f=export(p,d,p/"exports"/("test."+fmt),fmt)
                self.assertGreater(f.stat().st_size,0)
            self.assertIn("&lt;tekst&gt;",(p/"exports/test.html").read_text(encoding="utf-8"))
            with self.assertRaises(FileExistsError):export(p,d,p/"exports/test.txt","txt")
            source.write_bytes(b"modified")
            with self.assertRaises(ValueError):export(p,d,p/"exports/other.txt","txt")
    def test_review(self):
        rows=rows_for({"segments":[{"start":0,"end":1,"text":"test","review":True}]})
        self.assertIn("DO WERYFIKACJI",rows[0][3])
