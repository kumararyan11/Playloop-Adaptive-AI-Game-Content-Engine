"""Exercise the adapter's retry path with scripted responses, not a live model."""
import json, unittest
from unittest.mock import patch
from engine import CATALOG, llm_generate
class Response:
    def __init__(self,cards): self.cards=cards
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def read(self): return json.dumps({"choices":[{"message":{"content":json.dumps({"candidates":self.cards})}}]}).encode()
class LLMTests(unittest.TestCase):
    def test_validation_retry(self):
        valid=[dict(CATALOG[k],hook="Ready to play?") for k in ("s1","s2","s3")]
        bad=dict(valid[0],answer=3)
        with patch.dict("os.environ",{"OPENAI_API_KEY":"test-token"}), patch("urllib.request.urlopen",side_effect=[Response([bad,valid[1]]),Response([valid[0],valid[2]])]) as mock:
            out,audit=llm_generate("science")
        self.assertEqual(mock.call_count,2)
        self.assertEqual({x["id"] for x in out},{"s1","s2","s3"})
        self.assertIn("grounding mismatch: answer",audit[0]["errors"])
    def test_no_key(self):
        with patch.dict("os.environ",{},clear=True):
            with self.assertRaises(RuntimeError): llm_generate("science")
if __name__=="__main__":unittest.main()
