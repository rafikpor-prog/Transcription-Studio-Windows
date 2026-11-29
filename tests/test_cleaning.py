import json, tempfile, unittest, wave, shutil
from pathlib import Path
from cleaning import clean
from studio import digest
@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class CleaningTest(unittest.TestCase):
    def test_derivatives_and_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/'test.wav'
            with wave.open(str(source),'wb') as w:
                w.setparams((1,2,16000,0,'NONE','not compressed')); w.writeframes(bytes(32000))
            sha=digest(source); project=clean(source,root/'projects')
            self.assertEqual(digest(source),sha)
            self.assertEqual(digest(project/'source.wav'),sha)
            report=json.loads((project/'report.json').read_text(encoding='utf-8'))
            self.assertEqual(report['cleaning']['sha256'],digest(project/'enhanced.wav'))
            self.assertTrue((project/'enhanced-preview.wav').exists())
            self.assertIn('enhanced-preview.wav',(project/'index.html').read_text(encoding='utf-8'))
