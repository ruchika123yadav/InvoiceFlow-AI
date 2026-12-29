import hashlib
import json
import sqlite3
from pathlib import Path
from .extract import verify,Invoice

def connect(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path)
    db.row_factory=sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS invoices(
        id INTEGER PRIMARY KEY, source_hash TEXT UNIQUE, parsed_json TEXT NOT NULL,
        reasons TEXT NOT NULL, status TEXT NOT NULL, mode TEXT NOT NULL
    )""")
    return db

def submit(path,text,invoice,mode):
    digest=hashlib.sha256(text.strip().encode()).hexdigest()
    reasons=verify(invoice)
    with connect(path) as db:
        db.execute("INSERT OR IGNORE INTO invoices(source_hash,parsed_json,reasons,status,mode) VALUES(?,?,?,?,?)",
            (digest,invoice.model_dump_json(),json.dumps(reasons),"review_required" if reasons else "ready",mode))
        row=db.execute("SELECT * FROM invoices WHERE source_hash=?",(digest,)).fetchone()
        return serialize(row)

def serialize(row):
    return {"id":row["id"],"invoice":json.loads(row["parsed_json"]),"reasons":json.loads(row["reasons"]),"status":row["status"],"mode":row["mode"]}

def list_records(path):
    with connect(path) as db:
        return [serialize(r) for r in db.execute("SELECT * FROM invoices ORDER BY id DESC")]

def approve(path,id,invoice):
    reasons=verify(invoice)
    if reasons:raise ValueError("Please resolve validation issues first")
    with connect(path) as db:
        cursor=db.execute("UPDATE invoices SET parsed_json=?,reasons='[]',status='approved' WHERE id=? AND status!='approved'",(invoice.model_dump_json(),id))
        if not cursor.rowcount:raise LookupError("Invoice not found or already approved")
        return serialize(db.execute("SELECT * FROM invoices WHERE id=?",(id,)).fetchone())
