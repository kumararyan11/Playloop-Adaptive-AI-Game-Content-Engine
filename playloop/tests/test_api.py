import unittest, tempfile, threading, json, urllib.request
from pathlib import Path
from http.server import ThreadingHTTPServer
import app
class ApiTests(unittest.TestCase):
    def test_roundtrip(self):
        old=app.DB
        with tempfile.TemporaryDirectory() as d:
            app.DB=Path(d)/"test.sqlite3"
            server=ThreadingHTTPServer(("127.0.0.1",0),app.Handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            root=f"http://127.0.0.1:{server.server_port}"
            try:
                with urllib.request.urlopen(root) as r: self.assertIn(b"playloop",r.read().lower())
                with urllib.request.urlopen(root+"/api/feed?topic=food") as r: cards=json.load(r)["cards"]
                self.assertEqual(len(cards),18)
                for event in ("impression","complete","like"):
                    req=urllib.request.Request(root+"/api/event",data=json.dumps({"id":cards[0]["id"],"session":"test","event":event}).encode(),headers={"Content-Type":"application/json"})
                    with urllib.request.urlopen(req) as r: self.assertTrue(json.load(r)["ok"])
                with urllib.request.urlopen(root+"/api/stats") as r: result=json.load(r)
                self.assertEqual(result["impressions"],1);self.assertEqual(result["complete"],1);self.assertEqual(result["like"],1)
                with urllib.request.urlopen(root+"/api/evaluation") as r: self.assertEqual(json.load(r)["benchmark"]["cases"],126)
            finally:
                server.shutdown();server.server_close();thread.join();app.DB=old
if __name__=="__main__":unittest.main()
