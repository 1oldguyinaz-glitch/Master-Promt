"""Experimental single-owner, local-only ChatGPT plan connection.

No tokens in HTML, browser storage, GitHub, logs, or URLs.
Credentials live only in this process; restart requires reauthorization.
"""
import base64, hashlib, json, secrets, time, uuid, re
from urllib.parse import urlencode, urlsplit, parse_qs
from urllib.request import Request, urlopen
from pathlib import Path

ISSUER="https://auth.openai.com"
AUTH=ISSUER+"/api/accounts/authorize"
TOKEN=ISSUER+"/api/accounts/oauth/token"
API="https://api.openai.com/v1"
CALLBACK="http://127.0.0.1:8765/auth/callback"
SCOPE="openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
pending=None
session=None
registration=None

def _request(url, data=None, token=None, form=False):
    headers={"Accept":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    if data is not None:
        headers["Content-Type"]="application/x-www-form-urlencoded" if form else "application/json"
        data=(urlencode(data) if form else json.dumps(data)).encode()
    return urlopen(Request(url,data=data,headers=headers),timeout=120)

def _json(url, data=None, token=None, form=False):
    with _request(url,data,token,form) as r: return json.load(r)

def start(home):
    global pending
    import jwt
    p=Path(home)/"chatgpt-host-id"
    try: host=p.read_text().strip()
    except FileNotFoundError:
        host="urn:uuid:"+str(uuid.uuid4())
        p.write_text(host)
    verifier=secrets.token_urlsafe(64)
    state=secrets.token_urlsafe(32)
    nonce=secrets.token_urlsafe(32)
    client=registration["client_id"] if registration else "dynamic_agent_client"
    pending={"verifier":verifier,"state":state,"nonce":nonce,"client":client,"expires":time.time()+600}
    q={"client_id":client,"ext_agent_host_id":host,"response_type":"code",
       "redirect_uri":CALLBACK,"scope":SCOPE,"resource":API,"state":state,"nonce":nonce,
       "code_challenge_method":"S256","code_challenge":base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")}
    if not registration: q["agent_name_hint"]="AXIS OMNI"
    return AUTH+"?"+urlencode(q)

def preferred_model(models):
    """Prefer an explicitly advertised Sol 6.2 Medium; never infer a provider slug."""
    matches = []
    for model in models:
        label = re.sub(r"[^a-z0-9]+", " ", model.get("display_name", "").lower())
        if all(word in label.split() for word in ("6", "2", "sol", "medium")):
            matches.append(model["slug"])
    return matches[0] if len(matches) == 1 else ""


def complete(path):
    global pending,session,registration
    import jwt
    q=parse_qs(urlsplit(path).query)
    def val(k): return q.get(k,[""])[0]
    p=pending
    if not p or time.time()>p["expires"] or not secrets.compare_digest(val("state"),p["state"]):
        raise ValueError("Invalid or expired authorization")
    pending=None
    if val("error") or not val("code"): raise ValueError("Authorization not granted")
    client=val("client_id") or p["client"]
    if client=="dynamic_agent_client" or not client.startswith("oaiapp_"): raise ValueError("Registration incomplete")
    if p["client"]!="dynamic_agent_client" and client!=p["client"]: raise ValueError("Client mismatch")
    t=_json(TOKEN,{"grant_type":"authorization_code","client_id":client,"code":val("code"),
        "code_verifier":p["verifier"],"redirect_uri":CALLBACK,"resource":API},form=True)
    key=jwt.PyJWKClient(ISSUER+"/.well-known/jwks.json").get_signing_key_from_jwt(t["id_token"]).key
    claims=jwt.decode(t["id_token"],key,algorithms=["RS256"],issuer=ISSUER,audience=client,options={"require":["exp","iss","aud","sub","nonce"]})
    if not secrets.compare_digest(str(claims["nonce"]),p["nonce"]): raise ValueError("Nonce mismatch")
    if registration and claims["sub"]!=registration["sub"]: raise ValueError("Account mismatch")
    if "chatgpt.tokens.use.direct" not in t.get("scope","").split(): raise ValueError("ChatGPT plan permission not granted")
    candidate={"client_id":client,"sub":claims["sub"],"email":claims.get("email",""),"access_token":t["access_token"],
       "refresh_token":t.get("refresh_token"),"expires":time.time()+int(t["expires_in"])}
    catalog=_json(API+"/models",token=candidate["access_token"])
    models=[m for m in catalog.get("models",[]) if m.get("visibility")=="list" and m.get("slug")]
    if not models: raise ValueError("No eligible models")
    candidate["model"]=preferred_model(models)
    candidate["models"]=[{"slug":m["slug"],"name":m.get("display_name",m["slug"])} for m in models]
    registration={"client_id":client,"sub":claims["sub"]}
    session=candidate

def status():
    return {"connected":bool(session),"model":session["model"] if session else "",
       "email":session["email"] if session else "","models":session["models"] if session else []}

def select_model(slug):
    if not session or slug not in [m["slug"] for m in session["models"]]: raise ValueError("Unknown model")
    session["model"]=slug

def access():
    if not session: raise ValueError("Connect ChatGPT first")
    if time.time()+60>=session["expires"]:
        if not session.get("refresh_token"): raise ValueError("Reconnect ChatGPT")
        t=_json(TOKEN,{"grant_type":"refresh_token","client_id":session["client_id"],
            "refresh_token":session["refresh_token"],"resource":API},form=True)
        if "scope" in t and "chatgpt.tokens.use.direct" not in t["scope"].split(): raise ValueError("Plan permission removed")
        session.update(access_token=t["access_token"],refresh_token=t.get("refresh_token",session["refresh_token"]),expires=time.time()+int(t["expires_in"]))
    return session["access_token"]

def disconnect():
    global session,pending
    s=session
    session=None
    pending=None
    if not s or not s.get("refresh_token"): return True
    try:
        cfg=_json(ISSUER+"/.well-known/openid-configuration")
        url=cfg["revocation_endpoint"]
        if urlsplit(url).scheme!="https" or urlsplit(url).hostname!="auth.openai.com": return False
        with _request(url,{"token":s["refresh_token"],"token_type_hint":"refresh_token","client_id":s["client_id"]},form=True) as r:
            return r.status==200
    except Exception: return False

def reply(instructions,messages):
    if not session or not session.get("model"):
        raise ValueError("Select an available model explicitly; preferred Sol Medium was not advertised.")
    payload={"model":session["model"],"instructions":instructions,"input":messages,"store":False,"stream":True}
    parts=[]; done=False
    with _request(API+"/responses",payload,access()) as r:
        for raw in r:
            if not raw.startswith(b"data:"): continue
            line=raw[5:].strip()
            if line==b"[DONE]": break
            event=json.loads(line)
            kind=event.get("type")
            if kind=="response.output_text.delta": parts.append(event.get("delta",""))
            elif kind=="response.completed": done=True
            elif kind in ("response.failed","response.incomplete","error"): raise RuntimeError("Model response did not complete")
    if not done or not parts: raise RuntimeError("No completed text response")
    return "".join(parts)[:60000]
