"""Playloop: grounded game generation, validation, and feedback ranking."""
import json, os, random, re, urllib.request
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).parent
CATALOG = {x["id"]: x for x in json.loads((ROOT/"data/catalog.json").read_text())}
TOPICS = sorted({x["topic"] for x in CATALOG.values()})
FIELDS = ("id","topic","kind","title","prompt","choices","answer","explanation")
HOOKS = ["Can you solve this in one shot?", "A tiny challenge for your next break.", "Trust your first instinct!"]

def baseline_validate(c):
    return isinstance(c, dict) and all(k in c for k in FIELDS) and isinstance(c["choices"], list) and len(c["choices"]) == 4 and type(c["answer"]) == int and 0 <= c["answer"] < 4

def validate(c, topic=None):
    if not baseline_validate(c): return ["invalid schema"]
    ref = CATALOG.get(c["id"]) if isinstance(c["id"], str) else None
    if ref is None: return ["unknown source"]
    errors = []
    if topic and c["topic"] != topic: errors.append("interest mismatch")
    for k in ("topic","kind","prompt","choices","answer","explanation"):
        if c[k] != ref[k]: errors.append("grounding mismatch: "+k)
    if not all(isinstance(x,str) for x in c["choices"]) or len({str(x).strip().lower() for x in c["choices"]}) != 4:
        errors.append("duplicate or invalid choices")
    if not isinstance(c["title"],str) or not 3 <= len(c["title"].strip()) <= 55:
        errors.append("invalid title")
    if "hook" in c and (not isinstance(c["hook"],str) or len(c["hook"])>120):
        errors.append("invalid hook")
    return errors

def fixture_generate(topic=None):
    return [dict(c, hook=HOOKS[i%len(HOOKS)]) for i,c in enumerate(CATALOG.values()) if not topic or c["topic"]==topic]

def prompt_for(topic):
    refs = [c for c in CATALOG.values() if c["topic"] == topic]
    return ("You design short original game cards. Return JSON object with key candidates, "
            "an array of three cards. Use only the supplied source records. Preserve id, topic, kind, "
            "prompt, choices, answer, explanation exactly. Rewrite only title (3–55 chars) and add "
            "hook (max 120 chars). No claims about prizes or users. Source records: "+json.dumps(refs))

def llm_generate(topic):
    """Optional real provider call; secrets stay server-side. No silent fallback."""
    token = os.environ.get("OPENAI_API_KEY")
    if not token: raise RuntimeError("Set OPENAI_API_KEY to enable live generation.")
    model = os.environ.get("OPENAI_MODEL","gpt-4.1-mini")
    endpoint = os.environ.get("OPENAI_CHAT_URL","https://api.openai.com/v1/chat/completions")
    def generate(correction=""):
        body = {"model":model,"messages":[{"role":"user","content":prompt_for(topic)+correction}],"response_format":{"type":"json_object"}}
        req = urllib.request.Request(endpoint, data=json.dumps(body).encode(), headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=30) as res:
            raw = json.load(res)
        cards = json.loads(raw["choices"][0]["message"]["content"])["candidates"]
        if not isinstance(cards,list): raise ValueError("candidates must be a list")
        return cards
    audit=[]
    accepted={}
    for attempt in range(2):
        cards=generate("" if attempt==0 else "\nRetry: correct these previous failures: "+json.dumps(audit))
        for c in cards:
            errors=validate(c,topic)
            if errors: audit.append({"attempt":attempt+1,"errors":errors})
            else: accepted[c["id"]]=c
        if len(accepted)>=3: break
    return list(accepted.values()),audit

def arm(card):
    return card["topic"]+":"+card["kind"]

def reward(event):
    # Explicit dislike/skip is negative; like or completing a correct/incorrect answer is positive.
    return int(event in ("like","complete"))

def rank(cards, events, rng=None, interests=()):
    """Thompson sample Bernoulli engagement; interest contributes a bounded cold-start prior."""
    rng = rng or random.Random()
    stats=defaultdict(lambda:[0,0])
    latest={}
    for e in events:
        if e.get("event") in ("like","dislike","complete","skip") and e.get("id") in CATALOG:
            # One reward per play session; explicit reaction supersedes completion.
            key=(e.get("session"),e["id"])
            old=latest.get(key)
            if old not in ("like","dislike") or e["event"] in ("like","dislike"):
                latest[key]=e["event"]
    for (_,cid),event in latest.items():
        s=stats[arm(CATALOG[cid])]
        s[0]+=reward(event); s[1]+=1-reward(event)
    result=[]
    for c in cards:
        pos,neg=stats[arm(c)]
        alpha=1+pos+(1 if c["topic"] in interests else 0)
        beta=1+neg
        result.append((rng.betavariate(alpha,beta),c))
    return [c for _,c in sorted(result,key=lambda x:x[0],reverse=True)]
