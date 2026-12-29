"""Run with python app.py; browse http://127.0.0.1:8000."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import json, sqlite3, os, time
from urllib.parse import urlparse, parse_qs
from engine import CATALOG, TOPICS, fixture_generate, llm_generate, rank

ROOT=Path(__file__).parent
DB=Path(os.environ.get("PLAYLOOP_DB",str(ROOT/"playloop.sqlite3")))
def connect():
    con=sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS events (id TEXT NOT NULL, session TEXT NOT NULL, event TEXT NOT NULL, ts REAL NOT NULL, UNIQUE(id,session,event))")
    return con
def events():
    with connect() as con:
        return [dict(zip(("id","session","event"),r)) for r in con.execute("SELECT id,session,event FROM events ORDER BY ts")]
def log_event(data):
    cid,sid,event=(data.get(k) for k in ("id","session","event"))
    if cid not in CATALOG or not isinstance(sid,str) or not 1<=len(sid)<=100 or event not in ("impression","complete","skip","like","dislike"):
        raise ValueError("invalid event")
    with connect() as con:
        con.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?)",(cid,sid,event,time.time()))
def stats():
    es=events(); impressions={(e["session"],e["id"]) for e in es if e["event"]=="impression"}
    counts={k:len({(e["session"],e["id"]) for e in es if e["event"]==k}&impressions) for k in ("complete","skip","like","dislike")}
    return dict(impressions=len(impressions),**counts)

class Handler(BaseHTTPRequestHandler):
    def send(self,status,body,typ="application/json; charset=utf-8"):
        if not isinstance(body,bytes): body=json.dumps(body).encode()
        self.send_response(status); self.send_header("Content-Type",typ); self.send_header("Content-Length",str(len(body))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        u=urlparse(self.path); q=parse_qs(u.query)
        if u.path=="/":
            return self.send(200,(ROOT/"static/index.html").read_bytes(),"text/html; charset=utf-8")
        if u.path=="/api/feed":
            interests=[x for x in q.get("topic",[]) if x in TOPICS]
            cards=rank(fixture_generate(),events(),interests=interests)
            return self.send(200,{"cards":cards,"topics":TOPICS,"live_enabled":bool(os.getenv("OPENAI_API_KEY"))})
        if u.path=="/api/stats":
            return self.send(200,stats())
        if u.path=="/api/evaluation":
            return self.send(200,json.loads((ROOT/"data/evaluation.json").read_text()))
        self.send(404,{"error":"not found"})
    def do_POST(self):
        try:
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<=16000: raise ValueError("invalid request size")
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict): raise ValueError("invalid object")
            if self.path=="/api/event":
                log_event(data); return self.send(200,{"ok":True})
            if self.path=="/api/generate":
                topic=data.get("topic")
                if topic not in TOPICS: raise ValueError("select a topic")
                cards,audit=llm_generate(topic)
                return self.send(200,{"cards":cards,"rejections":audit})
            return self.send(404,{"error":"not found"})
        except (ValueError,TypeError,KeyError) as e:
            self.send(400,{"error":str(e)})
        except Exception as e:
            self.send(503,{"error":"Generation unavailable. Check provider configuration and connectivity."})
if __name__=="__main__":
    with connect(): pass
    port=int(os.getenv("PORT",8000))
    print(f"Playloop running at http://127.0.0.1:{port}",flush=True)
    ThreadingHTTPServer(("127.0.0.1",port),Handler).serve_forever()
