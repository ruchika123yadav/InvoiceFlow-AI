import csv
import io
import os
from pathlib import Path
from typing import Literal
from fastapi import FastAPI,HTTPException,UploadFile,File,Form
from fastapi.responses import FileResponse,Response
from pydantic import BaseModel,Field,ValidationError
from .extract import extract,read_pdf,Invoice
from .store import submit,list_records,approve
ROOT=Path(__file__).resolve().parents[1]
app=FastAPI(title="InvoiceFlow",version="1.0")
def db():return os.getenv("INVOICE_DB",str(ROOT/".runtime/invoices.sqlite"))
class Document(BaseModel):
    text:str=Field(min_length=1,max_length=50000)
    mode:Literal["labeled","local-llm"]="labeled"
@app.get("/")
def home():return FileResponse(ROOT/"app/index.html")
@app.get("/health")
def health():return {"status":"ok"}
@app.post("/extract")
def parse(doc:Document):
    try:return submit(db(),doc.text,extract(doc.text,doc.mode),doc.mode)
    except (ValueError,ValidationError) as exc:raise HTTPException(422,"Invalid invoice text or field format.") from exc
    except Exception as exc:raise HTTPException(503,"Local model or extraction service unavailable.") from exc
@app.post("/pdf")
async def pdf(file:UploadFile=File(...),mode:Literal["labeled","local-llm"]=Form("labeled")):
    data=await file.read(5_000_001)
    if len(data)>5_000_000 or not data.startswith(b"%PDF-"):
        raise HTTPException(400,"Upload a text PDF up to 5 MB.")
    try:return parse(Document(text=read_pdf(data),mode=mode))
    except HTTPException:raise
    except Exception as exc:raise HTTPException(422,"Cannot read a text layer from this PDF.") from exc
@app.get("/invoices")
def invoices():return list_records(db())
@app.post("/invoices/{id}/approve")
def accept(id:int,invoice:Invoice):
    try:return approve(db(),id,invoice)
    except LookupError as exc:raise HTTPException(404,str(exc)) from exc
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
@app.get("/export")
def export():
    buffer=io.StringIO()
    cols=list(Invoice.model_fields)
    writer=csv.DictWriter(buffer,fieldnames=cols)
    writer.writeheader()
    for row in list_records(db()):
        if row["status"]=="approved":
            # Defend spreadsheet readers against formula injection.
            def cell(v):
                return "'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")) else v
            writer.writerow({k:cell(v) for k,v in row["invoice"].items()})
    return Response(buffer.getvalue(),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=approved.csv"})
