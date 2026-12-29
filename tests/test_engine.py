import unittest, copy, random
from engine import CATALOG, validate, baseline_validate, rank, fixture_generate
class EngineTests(unittest.TestCase):
    def test_clean(self):
        for c in fixture_generate(): self.assertEqual(validate(c),[])
    def test_wrong_answer(self):
        c=copy.deepcopy(CATALOG["s1"]); c["answer"]=2
        self.assertTrue(baseline_validate(c)); self.assertIn("grounding mismatch: answer",validate(c))
    def test_duplicate(self):
        c=copy.deepcopy(CATALOG["s1"]); c["choices"][1]=c["choices"][0]
        self.assertIn("duplicate or invalid choices",validate(c))
    def test_unknown(self):
        c=dict(CATALOG["s1"],id="bad"); self.assertEqual(validate(c),["unknown source"])
    def test_interest(self):
        self.assertIn("interest mismatch",validate(CATALOG["s1"],"food"))
    def test_rank_learns(self):
        cards=[CATALOG["s1"],CATALOG["f1"]]
        events=[{"session":str(i),"id":"s1","event":"like"} for i in range(25)]+[{"session":str(i),"id":"f1","event":"skip"} for i in range(25)]
        wins=sum(rank(cards,events,random.Random(i))[0]["id"]=="s1" for i in range(100))
        self.assertGreater(wins,95)
    def test_nonobject(self):
        self.assertEqual(validate(None),["invalid schema"])
    def test_explicit_dislike_overrides_completion(self):
        cards=[CATALOG["s1"],CATALOG["f1"]]
        events=[{"session":str(i),"id":"s1","event":e} for i in range(25) for e in ("complete","dislike")]
        wins=sum(rank(cards,events,random.Random(i))[0]["id"]=="f1" for i in range(100))
        self.assertGreater(wins,90)
if __name__=="__main__": unittest.main()
