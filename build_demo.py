"""Build a no-server demo for GitHub Pages; events stay in the current browser."""
from pathlib import Path
import json
ROOT=Path(__file__).parent
cards=json.loads((ROOT/"data/catalog.json").read_text())
evaluation=json.loads((ROOT/"data/evaluation.json").read_text())
html=(ROOT/"static/index.html").read_text()
source=html.index("async function api(")
end=html.index("\nfunction status", source)
impl=r'''const seedCards=__CARDS__, evalData=__EVAL__;
const storageKey="playloop-demo-events-v1";
function readEvents(){try{return JSON.parse(localStorage.getItem(storageKey)||"[]")}catch{return []}}
let localEvents=readEvents();
function gamma(n){let sum=0;for(let i=0;i<n;i++)sum-=Math.log(Math.max(Number.EPSILON,Math.random()));return sum}
function rankLocal(cards,selected){let last=new Map();for(let e of localEvents){if(e.event==="impression")continue;let k=e.session+":"+e.id,old=last.get(k);if(!old||!["like","dislike"].includes(old.event)||["like","dislike"].includes(e.event))last.set(k,e)}
let counts={};for(let e of last.values()){let c=cards.find(x=>x.id===e.id);if(!c)continue;let k=c.topic+":"+c.kind,v=counts[k]||[0,0];v[["like","complete"].includes(e.event)?0:1]++;counts[k]=v}
return cards.map(c=>{let [a,b]=counts[c.topic+":"+c.kind]||[0,0];let x=gamma(1+a+(selected.includes(c.topic)?1:0)),y=gamma(1+b);return {score:x/(x+y),c:{...c,hook:"A tiny challenge for your next break."}}}).sort((a,b)=>b.score-a.score).map(x=>x.c)}
async function api(url,body){
 if(url.startsWith("/api/feed")){let selected=new URLSearchParams(url.split("?")[1]||"").getAll("topic");return {cards:rankLocal(seedCards,selected),topics:[...new Set(seedCards.map(c=>c.topic))].sort(),live_enabled:false}}
 if(url==="/api/evaluation")return evalData;
 if(url==="/api/event"){if(!localEvents.some(e=>e.id===body.id&&e.event===body.event&&e.session===body.session)){localEvents.push(body);try{localStorage.setItem(storageKey,JSON.stringify(localEvents))}catch{}}return {ok:true}}
 if(url==="/api/stats"){let count=t=>new Set(localEvents.filter(e=>e.event===t).map(e=>e.session+":"+e.id)).size;return Object.fromEntries(["impression","complete","skip","like","dislike"].map(t=>[t==="impression"?"impressions":t,count(t)]))}
 throw Error("Live generation requires the Python server.")
}'''
impl=impl.replace("__CARDS__",json.dumps(cards)).replace("__EVAL__",json.dumps(evaluation))
html=html[:source]+impl+html[end:]
html=html.replace("Every play records anonymous events in the local database.", "This portable demo records anonymous events in your browser only.")
html=html.replace("Fixture mode · set OPENAI_API_KEY to enable live generation.","Portable fixture demo · use the Python server for live LLM generation.")
html=html.replace("No live generation yet.","Live generation is unavailable in this portable demo.")
(ROOT/"docs/index.html").write_text(html)
