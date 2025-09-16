import streamlit as st
import requests
import json
from datetime import datetime

st.set_page_config(page_title="SAP Procurement Co-Pilot", layout="wide", page_icon="🧭")

# --- Theme / CSS ---
with open("ui/fiori_theme.css", "r") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# --- Config ---
DEFAULT_API = "http://localhost:8000/copilot/invoke"
if "API_URL" not in st.session_state:
    st.session_state.API_URL = DEFAULT_API
if "last" not in st.session_state:
    st.session_state.last = None

def call_api(payload):
    try:
        resp = requests.post(st.session_state.API_URL, json={"input": payload}, timeout=120)
        resp.raise_for_status()
        return resp.json().get("output")
    except Exception as e:
        return f"ERROR: {e}"

def pretty_json(obj):
    try:
        return json.dumps(obj if isinstance(obj, (dict, list)) else json.loads(obj), indent=2, ensure_ascii=False)
    except Exception:
        return str(obj)

# --- Header ---
col1, col2 = st.columns([0.7, 0.3])
with col1:
    st.markdown('<div class="fiori-card"><h3>🧭 SAP Procurement Co-Pilot</h3><span class="subtle">OData-only • LLM-assisted • Policy-aware</span></div>', unsafe_allow_html=True)
with col2:
    with st.popover("⚙️ Settings"):
        st.text_input("Backend API URL", value=st.session_state.API_URL, key="API_URL", help="Your FastAPI+LangServe endpoint for /copilot/invoke")
        st.caption("Example: http://localhost:8000/copilot/invoke")

# --- KPI / Tiles row (live via /kpi) ---
def fetch_kpis():
    api_base = st.session_state.API_URL.replace("/copilot/invoke", "")
    try:
        payload = {
            "metrics": [
                {"id": "open_prs", "path": "/API_PURCHASEREQ_PROCESS_SRV/A_PurchaseRequisition/$count"},
                {"id": "pending_po_release", "path": "/API_PURCHASEORDER_PROCESS_SRV/A_PurchaseOrder/$count"},
                {"id": "blocked_vendors", "path": "/API_BUSINESS_PARTNER/A_Supplier/$count"}
            ]
        }
        r = requests.post(api_base + "/kpi", json=payload, timeout=60)
        r.raise_for_status()
        return r.json().get("kpis", {})
    except Exception as e:
        return {"error": str(e)}

kpis = fetch_kpis()
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(f'<div class="fiori-card"><div class="subtle"><img src="ui/icons/pr.svg" width="18"> Open PRs</div><div class="kpi-value">{kpis.get("open_prs","-")}</div></div>', unsafe_allow_html=True)
with k2:
    st.markdown(f'<div class="fiori-card"><div class="subtle"><img src="ui/icons/po.svg" width="18"> Pending PO Releases</div><div class="kpi-value">{kpis.get("pending_po_release","-")}</div></div>', unsafe_allow_html=True)
with k3:
    st.markdown(f'<div class="fiori-card"><div class="subtle"><img src="ui/icons/vendor.svg" width="18"> Blocked Vendors</div><div class="kpi-value">{kpis.get("blocked_vendors","-")}</div></div>', unsafe_allow_html=True)
with k4:
    st.markdown(f'<div class="fiori-card"><div class="subtle"><img src="ui/icons/sync.svg" width="18"> Last Sync</div><div class="kpi-value">{datetime.now().strftime("%H:%M")}</div></div>', unsafe_allow_html=True)

# --- Action grid ---
st.markdown('<div class="section-title">Quick Actions</div>', unsafe_allow_html=True)
a1, a2, a3 = st.columns(3)

with a1:
    st.markdown('<div class="fiori-card"><h4>📦 Track PO</h4><span class="subtle">Check header + GR/Invoice</span>', unsafe_allow_html=True)
    po = st.text_input("PO Number", value="4500001234", key="po_track")
    if st.button("Track", type="primary", use_container_width=True):
        payload = {"intent":"TRACK_PO_STATUS","slots":{"PurchaseOrder": po}}
        st.session_state.last = call_api(payload)
    st.markdown('</div>', unsafe_allow_html=True)

with a2:
    st.markdown('<div class="fiori-card"><h4>🧾 Create PR</h4><span class="subtle">Single-item demo</span>', unsafe_allow_html=True)
    colp1, colp2 = st.columns(2)
    with colp1:
        mat = st.text_input("Material", value="MAT-1001")
        plant = st.text_input("Plant", value="1710")
        qty = st.text_input("Quantity", value="3")
    with colp2:
        uom = st.text_input("Unit", value="EA")
        aac = st.text_input("Acct Assignment", value="K")
        cc = st.text_input("Cost Center", value="100-200")
    desc = st.text_input("Short Text", value="Created by Co-Pilot")
    if st.button("Create PR", type="primary", use_container_width=True):
        payload = {
            "intent":"CREATE_PR",
            "slots":{
                "header":{"PurchaseRequisitionType":"NB","PurReqnDescription":desc},
                "items":[{"Material":mat,"Plant":plant,"RequestedQuantity":qty,"Unit":uom,"AcctAssignmentCategory":aac,"CostCenter":cc}]
            }
        }
        st.session_state.last = call_api(payload)
    st.markdown('</div>', unsafe_allow_html=True)

with a3:
    st.markdown('<div class="fiori-card"><h4>🧑‍💼 Vendor Lookup</h4><span class="subtle">Find by BP name</span>', unsafe_allow_html=True)
    query = st.text_input("Vendor Name contains", value="INFOSYS")
    top = st.number_input("Top", min_value=1, max_value=100, value=5, step=1)
    if st.button("Search", type="primary", use_container_width=True):
        payload = {"intent":"SEARCH_VENDOR","slots":{"Query":query,"top":top}}
        st.session_state.last = call_api(payload)
    st.markdown('</div>', unsafe_allow_html=True)

# --- Conversational & JSON Intent Tabs ---
st.markdown('<div class="section-title">Conversational & Advanced</div>', unsafe_allow_html=True)
t1, t2 = st.tabs(["Ask (free text)", "JSON Intent"])

with t1:
    q = st.text_area("Ask a question (policies, processes, or data)", placeholder="e.g., What is the approval threshold for INR 60,000?")
    if st.button("Ask", key="ask_btn"):
        st.session_state.last = call_api({"question": q})

with t2:
    default_intent = {
        "intent":"GET_PO",
        "slots":{"PurchaseOrder":"4500001234"}
    }
    s = st.text_area("Intent JSON", value=json.dumps(default_intent, indent=2))
    if st.button("Send Intent", key="intent_btn"):
        try:
            payload = json.loads(s)
            st.session_state.last = call_api(payload)
        except Exception as e:
            st.error(f"Invalid JSON: {e}")

# --- Response Panel ---
st.markdown('<div class="section-title">Response</div>', unsafe_allow_html=True)
if st.session_state.last:
    st.markdown(f"""<pre class="fiori-json">{pretty_json(st.session_state.last)}</pre>""", unsafe_allow_html=True)
else:
    st.info("No response yet. Try a Quick Action or ask a question.")
