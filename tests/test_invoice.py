import os
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal
from fastapi.testclient import TestClient
from app.main import app,ROOT
from app.extract import Invoice,extract,verify
from app.store import submit,approve
class TestInvoice(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.db=Path(self.temp.name)/"invoice.db"
    def tearDown(self):self.temp.cleanup()
    def sample(self,name):return (ROOT/"data"/name).read_text()
    def test_valid(self):
        invoice=extract(self.sample("invoice_valid.txt"))
        self.assertEqual(invoice.total,Decimal("1475"))
        self.assertEqual(verify(invoice),[])
    def test_mismatch_and_missing(self):
        self.assertIn("subtotal_plus_tax_mismatch",verify(extract(self.sample("invoice_mismatch.txt"))))
        self.assertIn("missing:tax",verify(extract(self.sample("invoice_missing.txt"))))
    def test_duplicate_and_review(self):
        txt=self.sample("invoice_mismatch.txt"); invoice=extract(txt)
        record=submit(self.db,txt,invoice,"labeled")
        self.assertEqual(submit(self.db,txt,invoice,"labeled")["id"],record["id"])
        with self.assertRaises(ValueError):approve(self.db,record["id"],invoice)
        fixed=invoice.model_copy(update={"total":Decimal("132")})
        self.assertEqual(approve(self.db,record["id"],fixed)["status"],"approved")
    def test_api_export(self):
        old=os.environ.get("INVOICE_DB");os.environ["INVOICE_DB"]=str(self.db)
        try:
            c=TestClient(app)
            rec=c.post("/extract",json={"text":self.sample("invoice_valid.txt")}).json()
            self.assertNotIn("NS-2026-001",c.get("/export").text)
            self.assertEqual(c.post(f"/invoices/{rec['id']}/approve",json=rec["invoice"]).status_code,200)
            self.assertIn("NS-2026-001",c.get("/export").text)
        finally:
            if old is None:os.environ.pop("INVOICE_DB",None)
            else:os.environ["INVOICE_DB"]=old
    def test_structured_llm_contract(self):
        # Adapter contract test; no external model/network involved.
        from langchain_core.runnables import RunnableLambda
        class Model:
            def with_structured_output(self,schema,method):
                return RunnableLambda(lambda _:schema(invoice_number="LLM-1",total="42.00"))
        self.assertEqual(extract("Synthetic invoice",mode="local-llm",model=Model()).invoice_number,"LLM-1")
