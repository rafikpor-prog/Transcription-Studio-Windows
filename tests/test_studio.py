import tempfile, unittest, wave, shutil
from pathlib import Path
import json
from studio import analyze, digest

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class ImportTest(unittest.TestCase):
    def test_silence_and_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "test audio.wav"
            with wave.open(str(source), "wb") as w:
                w.setparams((1,2,16000,0,"NONE","not compressed"))
                w.writeframes(bytes(32000))
            sha = digest(source)
            project = analyze(source, root/"projects")
            report = json.loads((project/"report.json").read_text(encoding="utf-8"))
            self.assertEqual(sha, digest(source))
            self.assertEqual(sha, digest(project/"source.wav"))
            self.assertEqual(sha, report["sha256"])
            self.assertTrue(report["quiet_intervals"])
    def test_invalid_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root/"invalid.txt"
            source.write_text("invalid")
            with self.assertRaises(RuntimeError):
                analyze(source,root/"projects")
            self.assertEqual(list((root/"projects").iterdir()), [])

if __name__ == "__main__":
    unittest.main()
