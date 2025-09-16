from fastapi import FastAPI
from langserve import add_routes
from pydantic_settings import BaseSettings
from typing import List, Dict, Any
from pydantic import BaseModel

from app.chains import build_copilot_chain
from app.tools.sap_odata import SapODataTool

class Settings(BaseSettings):
    OPENAI_API_KEY: str
    SAP_BASE_URL: str | None = None
    SAP_AUTH_MODE: str | None = "BASIC"
    SAP_USER: str | None = None
    SAP_PASS: str | None = None
    SAP_BEARER_TOKEN: str | None = None
    class Config:
        env_file = ".env"

settings = Settings()

app = FastAPI(title="SAP Procurement Co-Pilot (OData-only)")

copilot_chain = build_copilot_chain()
add_routes(app, copilot_chain, path="/copilot")

@app.get("/")
def root():
    return {"ok": True, "routes": ["/copilot/invoke", "/copilot/stream", "/kpi"]}

# --- KPI endpoint ---
class KpiMetric(BaseModel):
    id: str
    path: str

class KpiRequest(BaseModel):
    metrics: List[KpiMetric]

@app.post("/kpi")
def kpi_count(req: KpiRequest) -> Dict[str, Any]:
    tool = SapODataTool()
    results: Dict[str, Any] = {}
    for m in req.metrics:
        try:
            res = tool.run({"path": m.path, "method": "GET"})
            count = None
            if isinstance(res, dict):
                if "value" in res and isinstance(res["value"], (int, float, str)):
                    try:
                        count = int(res["value"])
                    except Exception:
                        pass
                elif "d" in res and isinstance(res["d"], dict) and "results" in res["d"]:
                    count = len(res["d"]["results"])
                elif "status" in res and "text" in res:
                    try:
                        count = int(str(res["text"]).strip())
                    except Exception:
                        pass
            elif isinstance(res, str):
                try:
                    count = int(res.strip())
                except Exception:
                    pass
            results[m.id] = count if count is not None else res
        except Exception as e:
            results[m.id] = {"error": str(e)}
    return {"kpis": results}
