import json
import os
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from hub_runners import HELPER_DIR, find_running_pids, spawn_logged_process, stop_external_process
from i18n import t as tr
from tracker_excel import PROJECTS_ROOT, sync_all_history

ACTIVE_FILE = HELPER_DIR / "active_project.txt"
CORE_SERVICES = {
    "autopilot": ("Autopilot", "core/autopilot.py"),
    "watcher": ("Watcher", "core/task_watcher.py"),
    "bridge": ("Mobile Bridge", "remote_bridge.py"),
}

def get_service_label(key: str) -> str:
    default_lbl = CORE_SERVICES.get(key, (key, ""))[0]
    return tr(f"svc.{key}", default_lbl)

def check_service_alive_sync(app, key: str) -> bool:
    if getattr(app, "_svc_stopped", {}).get(key): return False
    if key in app.svc_procs and app.svc_procs[key].poll() is None:
        return True
    if key in ("autopilot", "bridge"):
        port = 8765 if key == "autopilot" else 8766
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                return True
        except OSError:
            return False
    if key == "watcher":
        sf = HELPER_DIR / "watcher_status.json"
        if sf.exists():
            try:
                pid = int(json.loads(sf.read_text("utf-8")).get("pid") or 0)
                if pid > 0:
                    os.kill(pid, 0)
                    return True
            except Exception:
                pass
        return False
    _, scr = CORE_SERVICES[key]
    return len(find_running_pids(scr)) > 0

def start_single_service(app, key: str, is_auto_restart: bool = False) -> None:
    app.__dict__.setdefault("_svc_stopped", {})[key] = False
    if app._is_service_alive(key):
        return
    now = time.monotonic()
    last_ts_map = app.__dict__.setdefault("_svc_last_start_ts", {})
    if is_auto_restart:
        elapsed = now - last_ts_map.get(key, 0.0)
        if elapsed < 15.0:
            wait_ms = int((15.0 - elapsed) * 1000) + 100
            app.after(wait_ms, lambda k=key: start_single_service(app, k, is_auto_restart=True))
            return
    last_ts_map[key] = now
    _, scr = CORE_SERVICES[key]
    lbl = get_service_label(key)
    sp = HELPER_DIR / scr
    if not sp.exists():
        return
    app._log(f"🚀 {tr('svc.starting', 'Starting [{lbl}]...', lbl=lbl)}")
    app.svc_procs[key] = spawn_logged_process(
        key, sp, f"{key}.log",
        lambda l: app.after(0, lambda x=l: app._log(x)),
        lambda rc, report=None, k=key: app.after(0, lambda: app._on_service_exit(k, get_service_label(k), rc, report)),
    )

def stop_single_service(app, key: str) -> None:
    app.__dict__.setdefault("_svc_stopped", {})[key] = True
    app._svc_alive_cache[key] = False
    _, scr = CORE_SERVICES[key]
    lbl = get_service_label(key)
    if key in app.svc_procs and app.svc_procs[key].poll() is None:
        try:
            app.svc_procs[key].terminate()
        except Exception:
            pass
    app.svc_procs.pop(key, None)
    stop_external_process(scr)
    app._log(f"⏹ {tr('svc.stopped', 'Service [{lbl}] stopped.', lbl=lbl)}")

def call_autopilot_api(endpoint: str, payload: dict | None = None) -> dict | None:
    url = f"http://localhost:8765/{endpoint}"
    try:
        if payload is not None:
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
        else:
            req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None

def reset_factory_step_action(app) -> None:
    def _do() -> None:
        r1 = call_autopilot_api("/api/reset_task", {})
        r2 = call_autopilot_api("/api/resume", {})
        st = call_autopilot_api("/api/state")
        def _ui() -> None:
            app._log(
                f"🔄 {tr('factory.reset_done', 'Task reset and restarted from scratch!')}"
                if (r1 or r2)
                else f"⚠️ {tr('factory.port_unresponsive', 'Port 8765 unresponsive — force restarting AI Factory services...')}"
            )
            if st:
                app._ap_state = st
                app._svc_alive_cache["autopilot"] = True
            app._update_svc_btns()
        app.after(0, _ui)
    threading.Thread(target=_do, daemon=True).start()

def poll_autopilot_loop(app) -> None:
    def _worker() -> None:
        st = call_autopilot_api("/api/state")
        try:
            sync_all_history()
        except Exception:
            pass
        def _apply() -> None:
            if st is not None:
                app._ap_state = st
                app._svc_alive_cache["autopilot"] = True
            else:
                app._ap_state = {}
                app._svc_alive_cache["autopilot"] = False
            app._update_svc_btns()
            app.select_project(app.current_project, force=False)
        app.after(0, _apply)
    threading.Thread(target=_worker, daemon=True).start()
    app.after(2000, lambda: poll_autopilot_loop(app))
