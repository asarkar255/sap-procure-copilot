# SAP Procurement Co-Pilot (Python + FastAPI + LangChain + LangServe, OData-only)

Production-ready skeleton to build a Procurement Co-Pilot that talks to SAP **via HTTP OData** only.

## Features
- RAG over your procurement SOPs (Chroma vector store)
- Tool-calling agent with a single **sap_odata_tool** (CSRF, Basic/Bearer auth, PATCH/DELETE ETag handling)
- LangServe endpoints: `/copilot/invoke` and `/copilot/stream`
- Simple Streamlit UI with **intent buttons** that nudge tool calls

---

## 0) Setup
```bash
python -m venv .venv && source .venv/bin/activate   # (Windows: .venv\Scripts\activate)
pip install -r requirements.txt
cp .env.example .env
# Fill in OPENAI_API_KEY and SAP_* settings
```

## 1) Ingest docs (RAG)
Put your `.txt` policies into `knowledge_base/` (auto-created). Then:
```bash
python -m app.rag.ingest
```

## 2) Run API
```bash
uvicorn app.main:app --reload --port 8000
# Health:    GET http://localhost:8000/
# Invoke:    POST http://localhost:8000/copilot/invoke
# Streaming: POST http://localhost:8000/copilot/stream
```

### Example request
```bash
curl -X POST http://localhost:8000/copilot/invoke   -H "Content-Type: application/json"   -d '{"input":{"question":"List 5 latest POs via OData"}}'
```

## 3) Run UI
```bash
streamlit run ui/app.py
```
The UI sends **structured intents** to the backend so the agent prefers OData tool calls.

---

## 4) Intent examples (copy/paste into UI text box or buttons already provided)
```
{"intent":"GET_PO","slots":{"PurchaseOrder":"4500001234"}}
{"intent":"LIST_PO","slots":{"top":5}}
{"intent":"CREATE_PR","slots":{"header":{"PurchaseRequisitionType":"NB"}, "items":[{"Material":"MAT-1001","Plant":"1710","RequestedQuantity":"3","Unit":"EA","AcctAssignmentCategory":"K","CostCenter":"100-200"}]}}
{"intent":"UPDATE_PO_ITEM","slots":{"PurchaseOrder":"4500001234","PurchaseOrderItem":"00010","fields":{"OrderQuantity":"12"}}}
```

---

## Notes
- If your landscape uses OData V4 paths, update `SAP_BASE_URL` accordingly (e.g., `/sap/opu/odata4/sap/...`).
- For PATCH/DELETE, this skeleton uses `If-Match: *`. If you enforce concurrency, first GET the entity and pass the returned ETag in headers.
- Secure the API behind Nginx and add auth (API keys, OAuth2) before exposing externally.
