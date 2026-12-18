import sys
import threading
import time
import webbrowser
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from github_radar import DEFAULT_TOPICS, scan_github_leads
from mailer import send_safe_email
from multi_radar import scan_hn_hiring, scan_remotive_companies
from pitch_gen import generate_pitch
from site_enricher import enrich_all_websites
from storage import get_daily_sent_count, init_db, list_leads, update_lead_pitch, update_lead_status
from ui_html import DASHBOARD_HTML

app = FastAPI(title="Lead Radar")

class ScanRequest(BaseModel):
    topics: str = ""
    pushed_after: str = "2026-01-01"

class StatusRequest(BaseModel):
    id: int
    status: str

@app.on_event("startup")
def on_startup() -> None:
    init_db()

@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return DASHBOARD_HTML

@app.get("/api/leads")
def api_leads(filter: str = "ALL") -> list[dict]:
    flt = filter.strip().upper()
    if flt == "EMAIL":
        return list_leads(only_with_email=True)
    if flt == "SENT":
        return list_leads(status="SENT")
    return list_leads()

@app.post("/api/scan_all")
def api_scan_all(req: ScanRequest) -> dict[str, int]:
    r_hn = scan_hn_hiring()
    r_rem = scan_remotive_companies()
    topics = [t.strip() for t in req.topics.split(",") if t.strip()] or DEFAULT_TOPICS
    r_gh = scan_github_leads(topics=topics, pushed_after=req.pushed_after, per_topic=8)
    r_enr = enrich_all_websites(limit=25)
    return {
        "added": r_hn["added"] + r_rem["added"] + r_gh["added"],
        "enriched": r_enr["enriched"],
    }

@app.post("/api/scan")
def api_scan(req: ScanRequest) -> dict[str, int]:
    topics = [t.strip() for t in req.topics.split(",") if t.strip()] or DEFAULT_TOPICS
    return scan_github_leads(topics=topics, pushed_after=req.pushed_after)

@app.post("/api/scan_multi")
def api_scan_multi() -> dict[str, int]:
    r1 = scan_hn_hiring()
    r2 = scan_remotive_companies()
    return {"added": r1["added"] + r2["added"], "updated": r1["updated"] + r2["updated"]}

@app.post("/api/enrich")
def api_enrich() -> dict[str, int]:
    return enrich_all_websites(limit=35)

@app.get("/api/pitch/{lead_id}")
def api_pitch(lead_id: int) -> dict[str, str]:
    rows = list_leads()
    lead = next((r for r in rows if int(r["id"]) == lead_id), None)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    pitch = (lead.get("pitch_text") or "").strip()
    if not pitch:
        pitch = generate_pitch(lead)
        update_lead_pitch(lead_id, pitch)
    return {"pitch": pitch}

@app.post("/api/send_email/{lead_id}")
def api_send_email(lead_id: int) -> dict:
    rows = list_leads()
    lead = next((r for r in rows if int(r["id"]) == lead_id), None)
    if not lead:
        return {"ok": False, "msg": "Лид не найден"}
    pitch = (lead.get("pitch_text") or "").strip() or generate_pitch(lead)
    ok, msg = send_safe_email(lead_id, lead.get("email") or "", pitch)
    return {"ok": ok, "msg": msg}

@app.get("/api/quota")
def api_quota() -> dict[str, int]:
    return {"sent_today": get_daily_sent_count(), "daily_limit": 12}

@app.post("/api/status")
def api_status(req: StatusRequest) -> dict[str, bool]:
    return {"ok": update_lead_status(req.id, req.status)}

if __name__ == "__main__":
    init_db()
    if "--open" in sys.argv:
        threading.Thread(target=lambda: (time.sleep(1.0), webbrowser.open("http://127.0.0.1:8090")), daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=8090)
