import os
import ssl
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from github_radar import DEFAULT_TOPICS, scan_github_leads
from multi_radar import scan_arbeitnow_companies, scan_hn_hiring, scan_remotive_companies
from pitch_gen import generate_pitch
from site_enricher import enrich_all_websites
from storage import get_daily_sent_count, init_db, list_leads, update_lead_pitch, update_lead_status
from ui_html import DASHBOARD_HTML


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Lead Radar", lifespan=lifespan)
SCAN_STATE = {"running": False, "stage": "Готов к поиску", "added": 0, "enriched": 0}


class ScanRequest(BaseModel):
    topics: str = ""
    pushed_after: str = "2026-01-01"


class StatusRequest(BaseModel):
    id: int
    status: str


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


def _bg_scan_worker(topics_list: list[str] | None = None, pushed_after: str = "2026-01-01") -> None:
    SCAN_STATE.update({"running": True, "added": 0, "enriched": 0, "stage": "1/5 Сканирую GitHub репозитории..."})
    try:
        r0 = scan_github_leads(topics=topics_list or DEFAULT_TOPICS, pushed_after=pushed_after, per_topic=8)
        SCAN_STATE["added"] += r0["added"]
        SCAN_STATE["stage"] = f"2/5 Сканирую вакансии Hacker News (YC) (найдено: {SCAN_STATE['added']})..."
        r1 = scan_hn_hiring(max_items=120)
        SCAN_STATE["added"] += r1["added"]
        SCAN_STATE["stage"] = f"3/5 Сканирую Remotive SaaS (найдено: {SCAN_STATE['added']})..."
        r2 = scan_remotive_companies()
        SCAN_STATE["added"] += r2["added"]
        SCAN_STATE["stage"] = f"4/5 Сканирую EU вакансии (найдено: {SCAN_STATE['added']})..."
        r3 = scan_arbeitnow_companies()
        SCAN_STATE["added"] += r3["added"]
        SCAN_STATE["stage"] = "5/5 Проверяю сайты на Email и LinkedIn..."
        r4 = enrich_all_websites(limit=35)
        SCAN_STATE["enriched"] = r4["enriched"]
        SCAN_STATE["stage"] = f"Готово! Добавлено: +{SCAN_STATE['added']}, доп. email: +{SCAN_STATE['enriched']}"
    except Exception as exc:
        SCAN_STATE["stage"] = f"Ошибка: {exc}"
    finally:
        SCAN_STATE["running"] = False


@app.post("/api/scan")
@app.post("/api/scan_all")
def api_scan_all(req: ScanRequest) -> dict:
    if not SCAN_STATE["running"]:
        topics_list = [t.strip() for t in req.topics.split(",") if t.strip()] if req.topics else None
        threading.Thread(target=_bg_scan_worker, args=(topics_list, req.pushed_after), daemon=True).start()
    return {"ok": True, "running": True, "added": SCAN_STATE["added"], "updated": 0}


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
    update_lead_pitch(lead_id, pitch)
    return {"ok": False, "msg": "Отправка почты пока в ручном режиме через Gmail"}


@app.get("/api/quota")
def api_quota() -> dict[str, int]:
    return {"sent_today": get_daily_sent_count(), "daily_limit": 12}


@app.get("/api/preview", response_class=HTMLResponse)
def api_preview(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        ctx = ssl._create_unverified_context()
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 LeadRadar/1.0"})
        with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
            html = resp.read(350_000).decode("utf-8", errors="ignore")
        base_tag = f'<base href="{url}">'
        return html.replace("<head>", "<head>" + base_tag, 1) if "<head>" in html else base_tag + html
    except Exception as exc:
        return f"<body style='background:#0f172a;color:#f87171;font-family:sans-serif;padding:20px'>Не удалось загрузить превью: {exc}</body>"


@app.post("/api/status")
def api_status(req: StatusRequest) -> dict[str, bool]:
    return {"ok": update_lead_status(req.id, req.status)}


def _free_port_8090() -> None:
    ps = "Get-NetTCPConnection -LocalPort 8090 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess"
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    for ln in (res.stdout or "").splitlines():
        pid_str = ln.strip()
        if pid_str.isdigit():
            pid = int(pid_str)
            if pid > 0 and pid != os.getpid():
                subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)


if __name__ == "__main__":
    _free_port_8090()
    init_db()
    if "--no-open" not in sys.argv:
        threading.Thread(target=lambda: (time.sleep(1.0), webbrowser.open("http://127.0.0.1:8090")), daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=8090)
