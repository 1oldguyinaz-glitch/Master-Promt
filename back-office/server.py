#!/usr/bin/env python3
"""Local owner-only conversation workspace. No public hosting."""
import html, json, os, secrets, sqlite3, subprocess, time
import chatgpt_runtime as chatgpt
import projects
import operations
import sales_command
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from http.cookies import SimpleCookie
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]
HOME=Path.home()/".master-promt-office"
HOST="127.0.0.1"
PORT=8765
ORIGIN=f"http://{HOST}:{PORT}"
OWNER="1oldguyinaz-glitch"
MODEL=os.getenv("AXIS_OLLAMA_MODEL","")
CODE=secrets.token_urlsafe(18)
TOKEN=secrets.token_urlsafe(32)
CSRF=secrets.token_urlsafe(32)
ATTEMPTS=0
EXPIRES=0
reg=json.loads((ROOT/"axis-omni-commerce/config/agent-registry-v3.json").read_text(encoding="utf-8"))
AGENTS={x["id"]:{"name":x["name"],"role":x.get("function",x["name"])} for x in reg["primary_roles"]+reg["specialists"]}
AGENTS.update({"persona:"+k:{"name":k,"role":v} for k,v in reg["operating_personas"].items()})
def db():
    c=sqlite3.connect(HOME/"office.sqlite")
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c
def init():
    HOME.mkdir(mode=0o700,exist_ok=True)
    with db() as c:
        c.executescript("CREATE TABLE IF NOT EXISTS threads(id TEXT PRIMARY KEY,agent TEXT,title TEXT,updated INTEGER); CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,thread TEXT REFERENCES threads(id),role TEXT,content TEXT);")
        projects.init(c)
        operations.init(c)
        sales_command.init(c)
def reply(agent, msgs):
    if not MODEL and not chatgpt.status()['connected']: return None
    a=AGENTS[agent]
    prompt="You are an AXIS OMNI specialist: "+a["name"]+". "+a["role"]+". You have no external tools. Never claim work was executed externally. Distinguish facts and assumptions."
    prompt+="\n"+reg["continuous_improvement"]["owner_intent_review"]["instruction"]
    files={"P0":"AXIS_OMNI","P1":"AXIS","P2":"VERITY","P3":"DIRECTOR","P4":"BEACON"}
    if agent in files:
        p=ROOT/"axis-omni-commerce/prompts/roles"/(files[agent]+".md")
        if p.exists(): prompt+="\n"+p.read_text(encoding="utf-8")[:24000]
    if chatgpt.status()["connected"]:
        return chatgpt.reply(prompt,msgs[-24:])
    payload={"model":MODEL,"stream":False,"messages":[{"role":"system","content":prompt}]+msgs[-24:]}
    with urlopen(Request("http://127.0.0.1:11434/api/chat",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"}),timeout=120) as r:
        return json.load(r)["message"]["content"][:60000]
class Handler(BaseHTTPRequestHandler):
    def send(self,data,status=200,mime="application/json",cookie=None):
        raw=json.dumps(data).encode() if mime=="application/json" else data.encode()
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(raw)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if cookie: self.send_header("Set-Cookie",cookie)
        self.end_headers();self.wfile.write(raw)
    def log_message(self, format, *args):
        # Avoid logging OAuth callback codes or any request URLs.
        pass
    def safe_host(self):
        return self.headers.get("Host")==f"{HOST}:{PORT}"
    def authorized(self):
        try:
            c=SimpleCookie(self.headers.get("Cookie",""))
            return time.time()<EXPIRES and secrets.compare_digest(c["office"].value,TOKEN)
        except (KeyError,ValueError): return False
    def do_GET(self):
        if not self.safe_host(): return self.send({"error":"Invalid host"},403)
        if self.path=="/":
            return self.send((Path(__file__).parent/"index.html").read_text(encoding="utf-8"),mime="text/html")
        if self.path.startswith("/auth/callback?"):
            if not self.authorized(): return self.send("Owner session expired. Return to the back office.",403,mime="text/plain")
            try:
                chatgpt.complete(self.path)
                return self.send('<p>ChatGPT connected. <a href="/">Return to AXIS OMNI</a>.</p>',mime="text/html")
            except Exception:
                return self.send('<p>Connection not completed. No new plan access enabled. <a href="/">Return to AXIS OMNI</a>.</p>',400,mime="text/html")
        if not self.authorized(): return self.send({"error":"Sign in required"},401)
        if self.path=="/api/state":
            with db() as c: threads=[dict(x) for x in c.execute("SELECT * FROM threads ORDER BY updated DESC")]
            traffic=None
            p=Path.home()/".master-promt-traffic/history.json"
            if p.exists():
                try:
                    j=json.loads(p.read_text());traffic={"latest":j.get("latest"),"updated_at":j.get("updated_at")}
                except (OSError,ValueError): pass
            return self.send({"agents":AGENTS,"threads":threads,"owner":OWNER,"model":chatgpt.status()["model"] or MODEL,"chatgpt":chatgpt.status(),"csrf":CSRF,"traffic":traffic})
        if self.path=="/api/sales-command":
            with db() as c: return self.send(sales_command.data(c))
        if self.path=="/sales-command":
            return self.send((Path(__file__).parent/"sales-command.html").read_text(encoding="utf-8"),mime="text/html")
        if self.path=="/api/operations/summary":
            with db() as c: return self.send(operations.summary(c))
        if self.path.startswith("/api/operations/list/"):
            try:
                with db() as c: return self.send(operations.list_records(c,self.path.split("/")[-1]))
            except ValueError as e: return self.send({"error":str(e)},400)
        if self.path=="/api/projects":
            with db() as c: return self.send(projects.list_projects(c))
        if self.path.startswith("/api/project/"):
            try:
                with db() as c: return self.send(projects.detail(c,self.path.split("/")[-1]))
            except ValueError: return self.send({"error":"Unknown project"},404)
        if self.path.startswith("/api/thread/"):
            key=self.path.split("/")[-1]
            with db() as c:
                rows=[dict(x) for x in c.execute("SELECT role,content FROM messages WHERE thread=? ORDER BY id",(key,))]
            return self.send(rows)
        self.send({"error":"Not found"},404)
    def do_POST(self):
        global EXPIRES,ATTEMPTS
        if not self.safe_host() or self.headers.get("Origin")!=ORIGIN: return self.send({"error":"Origin denied"},403)
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=100000: return self.send({"error":"Invalid request size"},400)
            d=json.loads(self.rfile.read(n))
            if not isinstance(d,dict): raise ValueError()
        except (ValueError,TypeError): return self.send({"error":"Invalid request"},400)
        if self.path=="/api/login":
            ATTEMPTS+=1
            if ATTEMPTS>10: return self.send({"error":"Restart the local server to reset sign-in attempts"},429)
            if d.get("username")!=OWNER or not secrets.compare_digest(str(d.get("code","")),CODE): return self.send({"error":"Incorrect sign-in"},401)
            EXPIRES=time.time()+8*3600;ATTEMPTS=0
            return self.send({"ok":True},cookie=f"office={TOKEN}; Path=/; HttpOnly; SameSite=Lax")
        if not self.authorized() or self.headers.get("X-CSRF")!=CSRF: return self.send({"error":"Not authorized"},403)
        if self.path=="/api/logout":
            EXPIRES=0
            chatgpt.disconnect()
            return self.send({"ok":True},cookie="office=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")
        if self.path=="/api/chatgpt/connect":
            try: return self.send({"url":chatgpt.start(HOME)})
            except Exception: return self.send({"error":"Connection setup unavailable. Install PyJWT with crypto support; see README."},400)
        if self.path=="/api/chatgpt/disconnect":
            revoked=chatgpt.disconnect()
            return self.send({"revoked":revoked})
        if self.path=="/api/chatgpt/model":
            try: chatgpt.select_model(d.get("model")); return self.send({"ok":True})
            except Exception: return self.send({"error":"Model unavailable"},400)
        if self.path in ("/api/sales-command/lead","/api/sales-command/event","/api/sales-command/import"):
            try:
                action={"/api/sales-command/lead":sales_command.lead,"/api/sales-command/event":sales_command.event,"/api/sales-command/import":sales_command.import_events}[self.path]
                with db() as c: result=action(c,d)
                return self.send(result)
            except (ValueError,sqlite3.IntegrityError) as e: return self.send({"error":str(e)},400)
        if self.path in ("/api/operations/create","/api/operations/transition"):
            try:
                with db() as c:
                    result=operations.create(c,d) if self.path.endswith("/create") else operations.transition(c,d)
                return self.send(result)
            except ValueError as e: return self.send({"error":str(e)},400)
        if self.path=="/api/project/new":
            try:
                with db() as c: return self.send({"id":projects.create(c,d.get("objective"))})
            except ValueError as e: return self.send({"error":str(e)},400)
        if self.path=="/api/project/advance":
            if not MODEL and not chatgpt.status()["connected"]:
                return self.send({"error":"Connect and test a model first."},409)
            try:
                with db() as c: return self.send(projects.advance(c,d.get("id"),reply))
            except ValueError: return self.send({"error":"Unknown project"},404)
            except Exception: return self.send({"error":"Model request failed; completed steps retained. Retry this step."},502)
        if self.path=="/api/new":
            a=d.get("agent")
            if a not in AGENTS: return self.send({"error":"Unknown agent"},400)
            key=secrets.token_hex(12)
            with db() as c: c.execute("INSERT INTO threads VALUES(?,?,?,?)",(key,a,"New conversation",int(time.time())))
            return self.send({"id":key})
        if self.path=="/api/message":
            key=d.get("thread");msg=d.get("content")
            if not isinstance(msg,str) or not 0<len(msg.strip())<=30000: return self.send({"error":"Invalid message"},400)
            with db() as c:
                t=c.execute("SELECT * FROM threads WHERE id=?",(key,)).fetchone()
                if not t: return self.send({"error":"Unknown thread"},404)
                c.execute("INSERT INTO messages(thread,role,content) VALUES(?,?,?)",(key,"user",msg))
                c.execute("UPDATE threads SET title=?,updated=? WHERE id=?",((msg[:64] if t["title"]=="New conversation" else t["title"]),int(time.time()),key))
                messages=[dict(x) for x in c.execute("SELECT role,content FROM messages WHERE thread=? ORDER BY id",(key,))]
            try: result=reply(t["agent"],messages)
            except Exception: return self.send({"saved":True,"notice":"Assignment saved. Model request failed; no reply generated."})
            if result:
                with db() as c: c.execute("INSERT INTO messages(thread,role,content) VALUES(?,?,?)",(key,"assistant",result))
            return self.send({"saved":True,"notice":"" if result else "Assignment saved. Connect a local model to generate responses."})
        self.send({"error":"Not found"},404)
if __name__=="__main__":
    p=subprocess.run(["gh","api","--hostname","github.com","user"],capture_output=True,text=True)
    if p.returncode or json.loads(p.stdout).get("login","").lower()!=OWNER.lower():
        raise SystemExit("Authenticate as repository owner using GitHub CLI first.")
    init()
    print("Open "+ORIGIN+" | username: "+OWNER+" | session login code: "+CODE,flush=True)
    HTTPServer((HOST,PORT),Handler).serve_forever()
