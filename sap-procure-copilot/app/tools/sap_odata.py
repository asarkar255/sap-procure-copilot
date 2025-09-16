from typing import Optional, Type, Dict, Any
from pydantic import BaseModel
from langchain.tools import BaseTool
import os
import requests


class ODataInput(BaseModel):
    """Schema for SAP OData tool input."""
    path: str                 # e.g. "/API_PURCHASEORDER_PROCESS_SRV/A_PurchaseOrder?$top=5"
    method: str = "GET"       # GET | POST | PATCH | DELETE
    payload: Optional[Dict[str, Any]] = None
    headers: Optional[Dict[str, str]] = None  # optional extra headers


class SapODataTool(BaseTool):
    """LangChain tool wrapper to call SAP OData services via HTTP."""

    # 👉 Pydantic v2 requires annotations for inherited fields
    name: str = "sap_odata_tool"
    description: str = (
        "Call SAP OData/RAP via HTTP.\n"
        "Input must be a JSON object like:\n"
        "{path: '/SERVICE/EntitySet(...)?$filter=...', method: 'GET|POST|PATCH|DELETE', payload?: object}.\n"
        "Automatically handles CSRF token for POST/PATCH/DELETE and supports Basic or Bearer authentication."
    )
    args_schema: Type[BaseModel] = ODataInput

    # --- Session helper ---
    def _session(self) -> requests.Session:
        s = requests.Session()
        base = os.getenv("SAP_BASE_URL", "").rstrip("/")
        if not base:
            raise RuntimeError("SAP_BASE_URL not configured in environment")
        s.base_url = base

        # Authentication
        mode = os.getenv("SAP_AUTH_MODE", "BASIC").upper()
        if mode == "BASIC":
            user = os.getenv("SAP_USER")
            pw = os.getenv("SAP_PASS")
            if not user or not pw:
                raise RuntimeError("SAP_USER / SAP_PASS must be set for BASIC auth")
            s.auth = (user, pw)
        elif mode == "BEARER":
            token = os.getenv("SAP_BEARER_TOKEN")
            if not token:
                raise RuntimeError("SAP_AUTH_MODE=BEARER but SAP_BEARER_TOKEN not set")
            s.headers.update({"Authorization": f"Bearer {token}"})

        s.headers.update({
            "Accept": "application/json",
            "Content-Type": "application/json",
        })
        s.timeout = 60
        return s

    # --- CSRF fetch helper ---
    def _get_csrf(self, s: requests.Session) -> str:
        """Fetch CSRF token for modifying requests."""
        url = s.base_url + "/$metadata"
        r = s.get(url, headers={"x-csrf-token": "Fetch"})
        r.raise_for_status()
        token = r.headers.get("x-csrf-token")
        if not token:
            raise RuntimeError("Failed to fetch CSRF token from SAP")
        return token

    # --- Main run ---
    def _run(
        self,
        path: str,
        method: str = "GET",
        payload: Optional[dict] = None,
        headers: Optional[dict] = None,
    ):
        """Perform the OData call and return JSON/text result."""
        if not path.startswith("/"):
            path = "/" + path

        s = self._session()
        url = s.base_url + path
        method = method.upper()
        req_headers: Dict[str, str] = {}
        if headers:
            req_headers.update(headers)

        # For POST/PATCH/DELETE we need CSRF token
        if method in ("POST", "PATCH", "DELETE"):
            req_headers["x-csrf-token"] = self._get_csrf(s)

        try:
            if method == "GET":
                resp = s.get(url, headers=req_headers)
            elif method == "POST":
                resp = s.post(url, json=payload, headers=req_headers)
            elif method == "PATCH":
                req_headers.setdefault("If-Match", "*")  # ETag handling
                resp = s.patch(url, json=payload, headers=req_headers)
            elif method == "DELETE":
                req_headers.setdefault("If-Match", "*")
                resp = s.delete(url, headers=req_headers)
            else:
                return {"error": f"Unsupported method {method}"}

            # Handle status codes
            try:
                resp.raise_for_status()
            except requests.HTTPError:
                try:
                    return {"status": resp.status_code, "error": resp.json()}
                except Exception:
                    return {"status": resp.status_code, "error": resp.text}

            # Try JSON, else return plain text
            try:
                return resp.json()
            except ValueError:
                return {"status": resp.status_code, "text": resp.text}

        finally:
            s.close()
