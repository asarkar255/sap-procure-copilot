import requests
import streamlit as st
import json

API = st.secrets.get("API_URL", "http://localhost:8000/copilot/invoke")

st.set_page_config(page_title="SAP Procurement Co-Pilot", layout="wide")
st.title("🧭 SAP Procurement Co-Pilot (OData-only)")

with st.sidebar:
    st.header("Quick Actions (Intents)")
    if st.button("Track PO 4500001234"):
        payload = {"intent":"TRACK_PO_STATUS","slots":{"PurchaseOrder":"4500001234"}}
        resp = requests.post(API, json={"input": payload}, timeout=120).json()
        st.session_state["last"] = resp.get("output")
    if st.button("List latest 5 POs"):
        payload = {"intent":"LIST_PO","slots":{"top":5}}
        resp = requests.post(API, json={"input": payload}, timeout=120).json()
        st.session_state["last"] = resp.get("output")
    st.write("---")
    st.caption("Fill SAP creds & base URL in your .env.")

st.subheader("Ask or Send a Structured Intent")
tab1, tab2 = st.tabs(["Ask (free text)", "JSON Intent"])

with tab1:
    q = st.text_area("Question", placeholder="e.g., List 5 latest purchase orders via OData")
    if st.button("Ask"):
        resp = requests.post(API, json={"input": {"question": q}}, timeout=120)
        st.write(resp.json().get("output"))

with tab2:
    default_intent = {
        "intent":"GET_PO",
        "slots":{"PurchaseOrder":"4500001234"}
    }
    s = st.text_area("JSON", value=json.dumps(default_intent, indent=2))
    if st.button("Send Intent"):
        try:
            payload = json.loads(s)
            resp = requests.post(API, json={"input": payload}, timeout=120).json()
            st.write(resp.get("output"))
        except Exception as e:
            st.error(f"Invalid JSON: {e}")

st.write("---")
st.subheader("Last Response")
st.write(st.session_state.get("last", "—"))
