import unittest
from diarization import label_turns, assign, attribute, stamp
class SpeakerTest(unittest.TestCase):
    def test_labels(self):
        turns=label_turns([(5,6,"B"),(0,2,"A"),(7,8,"A")])
        self.assertEqual([t["speaker"] for t in turns],["G1","G2","G1"])
    def test_overlap(self):
        turns=label_turns([(0,3,"A"),(1,3,"B")])
        self.assertEqual(assign(1,3,turns)[:3],("?",True,True))
    def test_gap(self):
        self.assertEqual(assign(5,6,[])[:3],("?",True,False))
    def test_mixed(self):
        turns=label_turns([(0,1,"A"),(1,2,"B")])
        rows=attribute([dict(start=0,end=2,text="a b",words=[dict(start=0,end=1),dict(start=1,end=2)])],turns)
        self.assertEqual(rows[0]["speaker"],"?")
        self.assertEqual([w["speaker"] for w in rows[0]["words"]],["G1","G2"])
    def test_timestamp(self):
        self.assertEqual(stamp(3661.25),"01:01:01.250")
