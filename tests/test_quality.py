import unittest
from quality import metrics
class QualityTest(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(metrics("Zażółć, GĘŚ!","zażółć gęś")["wer"],0)
    def test_substitution(self):
        self.assertEqual(metrics("a b c","a x c")["word_errors"],1)
    def test_empty(self):
        self.assertIsNone(metrics("","a")["wer"])
    def test_insert(self):
        self.assertEqual(metrics("a","a b")["wer"],1)
