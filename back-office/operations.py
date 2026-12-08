"""Owner-only local operating ledger. Manual records, never external execution."""
import json, secrets, time
from decimal import Decimal, InvalidOperation

KINDS = {
    "crm": ("Lead", "Contacted", "Qualified", "Proposal", "Won", "Lost"),
    "finance": ("Planned", "Recorded", "Reconciled", "Void"),
    "fulfillment": ("Queued", "In progress", "Review", "Delivered", "Blocked"),
    "approval": ("Pending", "Approved internally", "Rejected"),
}
def init(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS operations_records(
        id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, stage TEXT NOT NULL,
        notes TEXT NOT NULL, cents INTEGER, created INTEGER NOT NULL, updated INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS operations_events(
        id INTEGER PRIMARY KEY, record_id TEXT NOT NULL, event TEXT NOT NULL, at INTEGER NOT NULL);
    """)
def list_records(c, kind):
    if kind not in KINDS: raise ValueError("Unknown record type")
    return [dict(x) for x in c.execute("SELECT * FROM operations_records WHERE kind=? ORDER BY updated DESC,id",(kind,))]
def _field(data,key,limit,required=False):
    v=data.get(key,"")
    if not isinstance(v,str) or len(v)>limit or (required and not v.strip()):
        raise ValueError("Invalid "+key)
    return v.strip()
def _cents(v):
    if v is None or v=="": return None
    if not isinstance(v,str) or len(v)>24: raise ValueError("Invalid amount")
    try:
        d=Decimal(v)
        if not d.is_finite() or abs(d)>Decimal("100000000") or d!=d.quantize(Decimal(".01")):
            raise ValueError("Use a finite amount with up to two decimals")
        return int(d*100)
    except InvalidOperation: raise ValueError("Invalid amount")
def create(c,data):
    kind=data.get("kind")
    if not isinstance(kind,str) or kind not in KINDS: raise ValueError("Unknown record type")
    title=_field(data,"title",180,True)
    notes=_field(data,"notes",4000)
    cents=_cents(data.get("amount"))
    if kind=="approval" and (cents is None or cents<0 or not notes):
        raise ValueError("Approval requires a nonnegative budget and an exact action in notes")
    if kind=="finance" and cents is None: raise ValueError("Finance requires an amount; negative for expense")
    key=secrets.token_hex(12); now=int(time.time())
    c.execute("INSERT INTO operations_records VALUES(?,?,?,?,?,?,?,?)",(key,kind,title,KINDS[kind][0],notes,cents,now,now))
    c.execute("INSERT INTO operations_events(record_id,event,at) VALUES(?,?,?)",(key,"created",now))
    return {"id":key}
def transition(c,data):
    key=data.get("id"); stage=data.get("stage")
    if not isinstance(key,str) or not isinstance(stage,str): raise ValueError("Invalid record or stage")
    row=c.execute("SELECT * FROM operations_records WHERE id=?",(key,)).fetchone()
    if row is None or stage not in KINDS[row["kind"]]: raise ValueError("Unknown record or stage")
    if stage==row["stage"]: return {"ok":True}
    if row["kind"]=="approval" and row["stage"]!="Pending": raise ValueError("Approval decision is final; create a new request")
    if row["kind"]=="approval" and stage=="Approved internally" and data.get("confirm") is not True:
        raise ValueError("Explicit owner confirmation required")
    now=int(time.time())
    c.execute("UPDATE operations_records SET stage=?,updated=? WHERE id=?",(stage,now,key))
    c.execute("INSERT INTO operations_events(record_id,event,at) VALUES(?,?,?)",(key,row["stage"]+" -> "+stage,now))
    return {"ok":True}
def summary(c):
    counts={k:len(list_records(c,k)) for k in KINDS}
    net=c.execute("SELECT COALESCE(SUM(cents),0) FROM operations_records WHERE kind='finance' AND stage IN ('Recorded','Reconciled')").fetchone()[0]
    pending=c.execute("SELECT COUNT(*) FROM operations_records WHERE kind='approval' AND stage='Pending'").fetchone()[0]
    return {"counts":counts,"recorded_net_cents":net,"pending_approvals":pending,"source":"Manual local ledger; not bank or revenue verification"}
