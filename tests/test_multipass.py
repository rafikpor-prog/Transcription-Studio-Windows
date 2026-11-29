import unittest
from multipass import compare
def seg(start,end,text):
    return dict(start=start,end=end,text=text,review=False)
class ComparisonTest(unittest.TestCase):
    def test_agreement(self):
        p={n:{"segments":[seg(0,2,"Dzień dobry")]} for n in ("original","dsp","normalized")}
        self.assertFalse(compare(p)[0]["review"])
    def test_disagreement_and_missing(self):
        p={"original":{"segments":[seg(0,2,"tak")]}, "dsp":{"segments":[seg(0,2,"nie"),seg(3,4,"test")]}}
        rows=compare(p)
        self.assertTrue(rows[0]["review"])
        self.assertEqual(rows[0]["text"],"tak")
        self.assertTrue(rows[1]["candidate_only"])
        self.assertTrue(rows[1]["review"])
