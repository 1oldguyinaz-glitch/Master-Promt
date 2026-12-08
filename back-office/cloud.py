"""Single-owner cloud pilot. No autonomous actions or subscription OAuth."""
import os, secrets, hmac, time, json, sqlite3
from pathlib import Path
from urllib.request import Request, urlopen
from flask import Flask, session, request, jsonify, send_from_directory
from functools import wraps
from threading import Lock

ROOT=Path(__file__).resolve().parents[1]
app=Flask(__name__, static_folder=None)
app.config.update(SECRET_KEY=os.environ["AXIS_SESSION_SECRET"], SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict", MAX_CONTENT_LENGTH=100000,
    PERMANENT_SESSION_LIFETIME=3600*8)
OWNER=os.environ["AXIS_OWNER_PASSWORD"]
if len(OWNER)<16 or len(app.secret_key)<32:
    raise RuntimeError("Set a strong owner password and session secret")
KEY=os.getenv("OPENAI_API_KEY","")
MODEL=os.getenv("AXIS_OPENAI_MODEL","gpt-5-mini")
DB=os.getenv("AXIS_DB_PATH","/tmp/axis-cloud.sqlite")
reg=json.loads((ROOT/"axis-omni-commerce/config/agent-registry-v3.json").read_text())
AGENTS={x["id"]:{"name":x["name"],"role":x.get("function",x["name"])} for x in reg["primary_roles"]+reg["specialists"]}
AGENTS.update({"persona:"+k:{"name":k,"role":v} for k,v in reg["operating_personas"].items()})
def db():
    c=sqlite3.connect(DB,timeout=10)
    c.row_factory=sqlite3.Row
    return c
with db() as c:
    c.executescript("CREATE TABLE IF NOT EXISTS threads(id TEXT PRIMARY KEY,agent TEXT,title TEXT,updated INTEGER); CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,thread TEXT,role TEXT,content TEXT);")
failures=[]
lock=Lock()
def error(msg, status): return jsonify(error=msg),status
def protected(fn):
    @wraps(fn)
    def run(*a,**k):
        if not session.get("owner"): return error("Sign in required",401)
        if request.method=="POST" and not hmac.compare_digest(request.headers.get("X-CSRF",""),session.get("csrf","!")):
            return error("Request denied",403)
        return fn(*a,**k)
    return run
@app.after_request
def headers(r):
    r.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer","Content-Security-Policy":"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
    return r
@app.get("/health")
def health(): return jsonify(ok=True)
@app.get("/")
def home(): return send_from_directory(ROOT/"back-office","cloud.html")
@app.get("/lab/<name>")
@protected
def lab(name):
    if name not in ("research-lab.html","customer-simulation.html"): return error("Not found",404)
    return send_from_directory(ROOT/"docs",name)
@app.post("/api/login")
def login():
    if not request.is_json: return error("JSON required",415)
    d=request.get_json(silent=True)
    if not isinstance(d,dict): return error("Invalid request",400)
    with lock:
        now=time.monotonic()
        failures[:]=[v for v in failures if now-v<300]
        if len(failures)>=12: return error("Too many attempts. Try again in five minutes.",429)
        if d.get("username")!="1oldguyinaz-glitch" or not hmac.compare_digest(str(d.get("code","")).encode(),OWNER.encode()):
            failures.append(now)
            return error("Incorrect sign in",401)
        failures.clear()
    session.clear()
    session.permanent=True
    session.update(owner=True,csrf=secrets.token_urlsafe(32),verified=False)
    return jsonify(ok=True)
@app.post("/api/logout")
@protected
def logout():
    session.clear()
    return jsonify(ok=True)
@app.get("/api/state")
@protected
def state():
    with db() as c: threads=[dict(x) for x in c.execute("SELECT * FROM threads ORDER BY updated DESC")]
    return jsonify(agents=AGENTS,threads=threads,owner="1oldguyinaz-glitch",model=MODEL if KEY and session.get("verified") else "",configured=bool(KEY),csrf=session["csrf"],traffic=None)
def infer(agent,messages):
    a=AGENTS[agent]
    prompt="You are AXIS OMNI specialist "+a["name"]+". "+a["role"]+". No external tools. Never claim external execution. Distinguish facts and assumptions."
    roles={"P0":"AXIS_OMNI","P1":"AXIS","P2":"VERITY","P3":"DIRECTOR","P4":"BEACON"}
    if agent in roles:
        p=ROOT/"axis-omni-commerce/prompts/roles"/(roles[agent]+".md")
        if p.exists(): prompt+="\n"+p.read_text()[:24000]
    payload={"model":MODEL,"instructions":prompt,"input":[{"role":m["role"],"content":m["content"][:12000]} for m in messages[-12:]],"max_output_tokens":2000,"store":False}
    with urlopen(Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+KEY,"Content-Type":"application/json"}),timeout=60) as r: out=json.load(r)
    result="\n".join(p["text"] for x in out.get("output",[]) if x.get("type")=="message" for p in x.get("content",[]) if p.get("type")=="output_text")
    if not result.strip(): raise RuntimeError("No text")
    return result
@app.post("/api/model/test")
@protected
def test():
    if not KEY: return error("Set OPENAI_API_KEY in Render first.",400)
    try: infer(next(iter(AGENTS)),[{"role":"user","content":"Reply with READY only."}])
    except Exception: return error("Provider test failed. Check API key, billing and model access.",502)
    session["verified"]=True
    return jsonify(ok=True)
@app.post("/api/model/disconnect")
@protected
def disconnect():
    session["verified"]=False
    return jsonify(ok=True)
@app.post("/api/new")
@protected
def new():
    d=request.get_json(silent=True)
    if not isinstance(d,dict) or not isinstance(d.get("agent"),str) or d["agent"] not in AGENTS: return error("Unknown agent",400)
    key=secrets.token_hex(12)
    with db() as c: c.execute("INSERT INTO threads VALUES(?,?,?,?)",(key,d["agent"],"New conversation",int(time.time())))
    return jsonify(id=key)
@app.get("/api/thread/<key>")
@protected
def thread(key):
    with db() as c: rows=[dict(x) for x in c.execute("SELECT role,content FROM messages WHERE thread=? ORDER BY id",(key,))]
    return jsonify(rows)
@app.post("/api/message")
@protected
def message():
    d=request.get_json(silent=True)
    if not isinstance(d,dict): return error("Invalid request",400)
    key,msg=d.get("thread"),d.get("content")
    if not isinstance(key,str) or not isinstance(msg,str) or not 0<len(msg.strip())<=30000: return error("Invalid message",400)
    with db() as c:
        t=c.execute("SELECT * FROM threads WHERE id=?",(key,)).fetchone()
        if not t: return error("Unknown thread",404)
        c.execute("INSERT INTO messages(thread,role,content) VALUES(?,?,?)",(key,"user",msg))
        c.execute("UPDATE threads SET title=?,updated=? WHERE id=?",((msg[:64] if t["title"]=="New conversation" else t["title"]),int(time.time()),key))
        messages=[dict(x) for x in c.execute("SELECT role,content FROM messages WHERE thread=? ORDER BY id",(key,))]
    if not KEY or not session.get("verified"): return jsonify(saved=True,notice="Saved for this pilot session. Connect and test the model first.")
    try: result=infer(t["agent"],messages)
    except Exception: return jsonify(saved=True,notice="Model request failed. No reply generated.")
    with db() as c: c.execute("INSERT INTO messages(thread,role,content) VALUES(?,?,?)",(key,"assistant",result))
    return jsonify(saved=True,notice="")
