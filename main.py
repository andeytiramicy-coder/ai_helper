from pathlib import Path
import sys
import threading
import time
import traceback
import webbrowser
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel

from github_radar import DEFAULT_TOPICS, LOG_FILE, get_rate_limit, log_debug, scan_github_leads
from multi_radar import scan_hn_hiring
from pitch_gen import generate_pitch
from site_enricher import enrich_all_websites
from storage import get_daily_sent_count, init_db, list_leads, update_lead_pitch, update_lead_status
from ui_html import DASHBOARD_HTML

app = FastAPI(title="Lead Radar")
SCAN_STATE = {"running": False, "stage": "Готов к запуску", "added": 0, "enriched": 0}

class ScanRequest(BaseModel):
    topics: str = ""
    pushed_after: str = "2026-01-01"
    only_github: bool = False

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

@app.get("/api/scan_status")
def api_scan_status() -> dict:
    return SCAN_STATE

@app.get("/api/rate_limit")
def api_rate_limit() -> dict:
    return get_rate_limit()

@app.get("/api/logs", response_class=PlainTextResponse)
def api_logs(lines: int = 120) -> str:
    p = Path(LOG_FILE)
    if not p.exists():
        return "Лог пока пуст (файл logs/scan_debug.log ещё не создан)."
    all_lines = p.read_text("utf-8", errors="ignore").splitlines()
    return "\n".join(all_lines[-max(1, min(lines, 500)):])

def _bg_scan_worker(topics_raw: str = "", pushed_after: str = "2026-01-01", only_github: bool = False) -> None:
    topic_list = [t.strip() for t in topics_raw.split(",") if t.strip()] or list(DEFAULT_TOPICS)
    SCAN_STATE.update(
        {
            "running": True,
            "added": 0,
            "enriched": 0,
            "stage": "GitHub: поиск репозиториев...",
        }
    )
    log_debug(f"Worker started | only_github={only_github} | topics={topic_list}")
    try:
        r0 = scan_github_leads(topics=topic_list, pushed_after=pushed_after)
        SCAN_STATE["added"] += int(r0.get("added", 0))
        repos_cnt = int(r0.get("scanned_repos", 0))
        gh_err = (r0.get("error") or "").strip()

        if gh_err:
            gh_info = f"GitHub ошибка: {gh_err} (репо: {repos_cnt}, +{r0.get('added', 0)})"
        else:
            gh_info = f"GitHub: проверено {repos_cnt} репо, добавлено +{r0.get('added', 0)}"

        if only_github:
            SCAN_STATE["stage"] = f"Готово! {gh_info}"
            return

        SCAN_STATE["stage"] = f"{gh_info} | 2/3 Hacker News..."
        r1 = scan_hn_hiring(max_items=120)
        SCAN_STATE["added"] += r1["added"]
        log_debug(f"HN hiring done: added={r1['added']}")
        SCAN_STATE["stage"] = f"{gh_info} | 3/3 Проверка сайтов (всего +{SCAN_STATE['added']})..."
        r4 = enrich_all_websites(limit=35)
        SCAN_STATE["enriched"] = r4["enriched"]
        log_debug(f"Site enricher done: enriched={r4['enriched']}")
        SCAN_STATE["stage"] = (
            f"Готово! {gh_info} | Всего: +{SCAN_STATE['added']}, сайтов: +{SCAN_STATE['enriched']}"
        )
    except Exception as exc:
        tb = traceback.format_exc()
        log_debug(f"WORKER EXCEPTION: {exc}\n{tb}")
        SCAN_STATE["stage"] = f"Ошибка: {exc}"
    finally:
        SCAN_STATE["running"] = False

@app.post("/api/scan")
@app.post("/api/scan_all")
def api_scan_all(req: ScanRequest) -> dict:
    if not SCAN_STATE["running"]:
        threading.Thread(
            target=_bg_scan_worker,
            args=(req.topics, req.pushed_after, req.only_github),
            daemon=True,
        ).start()
    return {"ok": True, "running": True}

@app.post("/api/enrich")
def api_enrich() -> dict[str, int]:
    return enrich_all_websites(limit=35)

@app.get("/api/pitch/{lead_id}")
def api_pitch(lead_id: int) -> dict[str, str]:
    rows = list_leads()
    lead = next((r for r in rows if int(r["id"]) == lead_id), None)
    if not lead:
        raise HTTPException(status_code=404, detail="Лид не найден")
    pitch = (lead.get("pitch_text") or "").strip()
    if not pitch:
        pitch = generate_pitch(lead)
        update_lead_pitch(lead_id, pitch)
    return {"pitch": pitch}

@app.get("/api/quota")
def api_quota() -> dict[str, int]:
    return {"sent_today": get_daily_sent_count(), "daily_limit": 12}

@app.post("/api/status")
def api_status(req: StatusRequest) -> dict[str, bool]:
    return {"ok": update_lead_status(req.id, req.status)}

def _free_port_8090() -> None:
    import os
    import subprocess

    ps = "Get-NetTCPConnection -LocalPort 8090 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess"
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    for ln in (res.stdout or "").splitlines():
        if ln.strip().isdigit() and int(ln.strip()) != os.getpid():
            subprocess.run(["taskkill", "/F", "/PID", ln.strip()], capture_output=True)

if __name__ == "__main__":
    _free_port_8090()
    init_db()
    if "--open" in sys.argv:
        threading.Thread(
            target=lambda: (time.sleep(1.0), webbrowser.open("http://127.0.0.1:8090")),
            daemon=True,
        ).start()
    uvicorn.run(app, host="127.0.0.1", port=8090)
