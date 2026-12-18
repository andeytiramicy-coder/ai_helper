import threading
import time
import webbrowser
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from github_radar import DEFAULT_TOPICS, scan_github_leads
from pitch_gen import generate_pitch
from storage import init_db, list_leads, update_lead_pitch, update_lead_status
from ui_html import DASHBOARD_HTML

app = FastAPI(title="Lead Radar")


class ScanRequest(BaseModel):
    topics: str = ""
    pushed_after: str = "2026-06-01"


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


@app.post("/api/scan")
def api_scan(req: ScanRequest) -> dict[str, int]:
    topics = [t.strip() for t in req.topics.split(",") if t.strip()] or DEFAULT_TOPICS
    return scan_github_leads(topics=topics, pushed_after=req.pushed_after)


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


@app.post("/api/status")
def api_status(req: StatusRequest) -> dict[str, bool]:
    ok = update_lead_status(req.id, req.status)
    return {"ok": ok}


def _open_browser() -> None:
    time.sleep(1.1)
    webbrowser.open("http://127.0.0.1:8090")


if __name__ == "__main__":
    init_db()
    threading.Thread(target=_open_browser, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=8090)
