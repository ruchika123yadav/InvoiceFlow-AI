# InvoiceFlow AI

Turn text-based invoices into validated structured records and an approval-ready accounts-payable export. All sample documents are synthetic.

![Invoice extraction and review](docs/architecture.svg)

## Workflow
1. Paste invoice text or upload a text-based PDF.
2. Extract fields using a label parser or LangChain structured output with a free local LLM.
3. Validate fields and currency, reconcile subtotal + tax against total, and flag missing fields.
4. Review/edit the extracted record, approve it, then download only approved rows as CSV.

SQLite persists the review queue; content hashing makes resubmission idempotent. Pydantic and Decimal enforce typed monetary fields. The CSV export protects against spreadsheet formula injection.

## Run locally
```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```
Open http://localhost:8000. Try the bundled text files under `data/`. The offline label parser requires recognizable labels; for flexible natural-language text use a local LLM. Install [Ollama](https://ollama.com/download), pull `qwen2.5:7b`, start Ollama and select **Local LLM extraction** (requires structured JSON support).

![Synthetic invoice validation outcomes](docs/review.svg)

```bash
python -m unittest discover -s tests -v
```
The service does not execute payment, upload invoice content externally, or retain raw invoice text. It is a local teaching application, not a production financial records system. Scanned-image PDFs need OCR; only text-layer extraction is included.

Docker (offline mode): `docker build -t invoiceflow-ai . && docker run --rm -p 8000:8000 invoiceflow-ai`. A local LLM in a separate container/host requires setting its reachable base URL.

[Real local-model smoke test](docs/local_model_smoke.json): Qwen2.5-1.5B via a llama.cpp-compatible server extracted the supplied sample and passed arithmetic validation. This is one example, not a measured extraction-accuracy benchmark.
