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

from github_radar import LOG_FILE, get_rate_limit, log_debug
from multi_radar import (
    scan_arbeitnow_companies,
    scan_hn_hiring,
    scan_remoteok,
    scan_remotive_companies,
    scan_work_with_indies,
    scan_wwr,
)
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
    if flt == "DIRECT":
        rows = list_leads()
        return [r for r in rows if (r.get("email") or r.get("twitter"))]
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
    SCAN_STATE.update({"running": True, "added": 0, "enriched": 0, "stage": "Запуск сбора по 6 источникам..."})
    log_debug("Worker started | GitHub disabled | scanning 6 startup/indie sources")

    stages = [
        ("1/7 HN Who is hiring", lambda: scan_hn_hiring(max_items=120)),
        ("2/7 Remote OK", scan_remoteok),
        ("3/7 We Work Remotely", scan_wwr),
        ("4/7 Work With Indies", scan_work_with_indies),
        ("5/7 Remotive", scan_remotive_companies),
        ("6/7 Arbeitnow", scan_arbeitnow_companies),
    ]

    try:
        for label, fn in stages:
            SCAN_STATE["stage"] = f"{label}... (найдено +{SCAN_STATE['added']})"
            res = fn()
            added = int(res.get("added", 0))
            SCAN_STATE["added"] += added
            log_debug(f"{label} done: added={added}")

        SCAN_STATE["stage"] = f"7/7 Поиск контактов на сайтах (всего +{SCAN_STATE['added']})..."
        r_enr = enrich_all_websites(limit=40)
        SCAN_STATE["enriched"] = int(r_enr.get("enriched", 0))
        log_debug(f"Site enricher done: enriched={SCAN_STATE['enriched']}")

        SCAN_STATE["stage"] = (
            f"Готово! Новых лидов: +{SCAN_STATE['added']}, доп. контактов с сайтов: +{SCAN_STATE['enriched']}"
        )
    except Exception as exc:
        tb = traceback.format_exc()
        log_debug(f"WORKER EXCEPTION: {exc}\n{tb}")
        SCAN_STATE["stage"] = f"Ошибка: {exc}"
    finally:
        SCAN_STATE["running"] = False

@app.post("/api/scan")
@app.post("/api/scan_all")
def api_scan_all(req: ScanRequest | None = None) -> dict:
    if not SCAN_STATE["running"]:
        topics = req.topics if req else ""
        pushed = req.pushed_after if req else "2026-01-01"
        threading.Thread(
            target=_bg_scan_worker,
            args=(topics, pushed, False),
            daemon=True,
        ).start()
    return {"ok": True, "running": True}


@app.post("/api/enrich")
def api_enrich() -> dict[str, int]:
    return enrich_all_websites(limit=40)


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
