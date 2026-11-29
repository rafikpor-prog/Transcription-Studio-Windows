import unittest
from ai_analysis import prompt,source_text
class AnalysisTest(unittest.TestCase):
    def test_reference(self):
        d={"segments":[{"start":0,"end":2,"speaker":"G1","text":"Test","review":True}]}
        self.assertIn("[R1]",source_text(d))
        self.assertIn("NIEPEWNE",source_text(d))
        self.assertEqual(len(prompt(d,"summary")),2)
    def test_limit(self):
        with self.assertRaises(ValueError):
            prompt({"segments":[{"start":0,"end":1,"text":"x"*25000}]},"summary")
