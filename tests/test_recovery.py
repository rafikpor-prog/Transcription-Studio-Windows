import json, tempfile, unittest, shutil, wave, math, struct
from pathlib import Path
from recovery import recovery
from studio import digest
@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class RecoveryTest(unittest.TestCase):
    def test_normalization(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/'test.wav'
            with wave.open(str(source),'wb') as w:
                w.setparams((1,2,16000,0,'NONE','not compressed'))
                w.writeframes(b''.join(struct.pack('<h',int(1500*math.sin(2*math.pi*440*i/16000))) for i in range(32000)))
            sha=digest(source); project=recovery(source,root/'projects'); r=json.loads((project/'report.json').read_text(encoding='utf-8'))
            self.assertEqual(digest(source),sha)
            self.assertEqual(r['recovery']['sha256'],digest(project/'normalized.wav'))
            self.assertEqual(r['recovery']['normalization'],'completed')
    def test_silence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/'silence.wav'
            with wave.open(str(source),'wb') as w:
                w.setparams((1,2,16000,0,'NONE','not compressed')); w.writeframes(bytes(32000))
            project=recovery(source,root/'projects'); r=json.loads((project/'report.json').read_text(encoding='utf-8'))
            self.assertTrue(r['recovery']['normalization'].startswith('skipped'))
