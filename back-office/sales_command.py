"""Owner-only sales ledger. No provider calls; imports are owner-attested, not verified."""
import sqlite3, uuid, re
from datetime import datetime, timezone

KINDS = ("email_sent","email_delivered","email_bounced","email_opened","email_clicked","email_replied","opt_out","website_visited","audit_requested","lead_interested","phone_provided","ai_call_consent","call_attempted","call_connected","appointment_booked","checkout_started","checkout_abandoned","sale_closed","call_sale_closed","upgrade_purchased","enterprise_purchased","payment_received","refund","subscription_started","subscription_ended","expense")
MONEY = {"payment_received","refund","subscription_started","expense"}
SOURCES = {"manual","gmail","email_provider","website","retell","calendar","stripe","accounting"}
def init(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS sales_leads(
      id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE, name TEXT NOT NULL,
      phone TEXT NOT NULL, campaign TEXT NOT NULL, created TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS sales_events(
      seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE,
      lead_id TEXT NOT NULL REFERENCES sales_leads(id), kind TEXT NOT NULL,
      occurred TEXT NOT NULL, source TEXT NOT NULL, external_id TEXT NOT NULL,
      amount_cents INTEGER NOT NULL, subscription_id TEXT NOT NULL, note TEXT NOT NULL,
      UNIQUE(source,external_id));
    CREATE INDEX IF NOT EXISTS sales_events_lead ON sales_events(lead_id,kind);
    """)
def field(d,k,limit=200,required=False):
    v=d.get(k,"")
    if not isinstance(v,str) or len(v)>limit or (required and not v.strip()):
        raise ValueError("Invalid "+k)
    return v.strip()
def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
def timestamp(d):
    raw=field(d,"occurred",60)
    if not raw: return now()
    try:
        t=datetime.fromisoformat(raw.replace("Z","+00:00"))
        if t.tzinfo is None: raise ValueError()
        return t.astimezone(timezone.utc).isoformat(timespec="seconds")
    except ValueError: raise ValueError("Use ISO timestamp with timezone")
def lead(c,d):
    email=field(d,"email",254,True).lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email): raise ValueError("Invalid email")
    name=field(d,"name",200)
    phone=field(d,"phone",50)
    campaign=field(d,"campaign",120) or "Unassigned"
    old=c.execute("SELECT * FROM sales_leads WHERE email=?",(email,)).fetchone()
    if old:
        # Preserve original acquisition campaign and existing data unless supplied.
        c.execute("UPDATE sales_leads SET name=?,phone=? WHERE id=?",(name or old["name"],phone or old["phone"],old["id"]))
        return {"id":old["id"],"existing":True}
    key=uuid.uuid4().hex
    c.execute("INSERT INTO sales_leads VALUES(?,?,?,?,?,?)",(key,email,name,phone,campaign,now()))
    return {"id":key,"existing":False}
def event(c,d):
    key=field(d,"lead_id",64,True)
    if not c.execute("SELECT 1 FROM sales_leads WHERE id=?",(key,)).fetchone(): raise ValueError("Unknown lead")
    kind=field(d,"kind",40,True)
    if kind not in KINDS: raise ValueError("Unknown event type")
    source=field(d,"source",40) or "manual"
    if source not in SOURCES: raise ValueError("Unknown source")
    ext=field(d,"external_id",200)
    if source!="manual" and not ext: raise ValueError("Provider imports require a stable external event ID")
    ext=ext or uuid.uuid4().hex
    cents=d.get("amount_cents",0)
    if type(cents) is not int or not 0<=cents<=1000000000: raise ValueError("Invalid amount in cents")
    if kind in MONEY and cents<=0: raise ValueError("Positive amount required")
    if kind not in MONEY and cents: raise ValueError("Amount not allowed for this event")
    sub=field(d,"subscription_id",200)
    if kind in ("subscription_started","subscription_ended") and not sub: raise ValueError("Subscription ID required")
    if kind not in ("subscription_started","subscription_ended") and sub: raise ValueError("Subscription ID only applies to subscription events")
    note=field(d,"note",1000)
    at=timestamp(d)
    old=c.execute("SELECT * FROM sales_events WHERE source=? AND external_id=?",(source,ext)).fetchone()
    if old:
        if (old["lead_id"],old["kind"],old["amount_cents"],old["subscription_id"])!=(key,kind,cents,sub):
            raise ValueError("External event ID conflicts with existing record")
        return {"id":old["id"],"duplicate":True}
    id=uuid.uuid4().hex
    c.execute("INSERT INTO sales_events(id,lead_id,kind,occurred,source,external_id,amount_cents,subscription_id,note) VALUES(?,?,?,?,?,?,?,?,?)",(id,key,kind,at,source,ext,cents,sub,note))
    return {"id":id,"duplicate":False}
def import_events(c,d):
    rows=d.get("events")
    if not isinstance(rows,list) or not 1<=len(rows)<=250: raise ValueError("Import 1–250 normalized events")
    created=duplicates=0
    for row in rows:
        if not isinstance(row,dict): raise ValueError("Each event must be an object")
        row=dict(row)
        if not row.get("lead_id"):
            row["lead_id"]=lead(c,row)["id"]
        result=event(c,row)
        if result["duplicate"]: duplicates+=1
        else: created+=1
    return {"created":created,"duplicates":duplicates}
def data(c):
    leads=[dict(x) for x in c.execute("SELECT * FROM sales_leads ORDER BY created DESC,id")]
    events=[dict(x) for x in c.execute("SELECT * FROM sales_events ORDER BY occurred,seq")]
    return {"leads":leads,"events":events,"kinds":KINDS,"sources":sorted(SOURCES),"mode":"owner-recorded","integration_status":"No live provider synchronization configured"}
