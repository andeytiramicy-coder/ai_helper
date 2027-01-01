
# --- SAFE_STDIO_FIX ---
import os as _os, sys as _sys
for _sn in ('stdout', 'stderr'):
    try:
        getattr(_sys, _sn).write(' \b')
        getattr(_sys, _sn).flush()
    except Exception:
        setattr(_sys, _sn, open(_os.devnull, 'w', encoding='utf-8', errors='replace'))
# --- END_SAFE_STDIO_FIX ---
import os, sys
for _s in ('stdout', 'stderr'):
    try:
        getattr(sys, _s).write('')
    except Exception:
        setattr(sys, _s, open(os.devnull, 'w', encoding='utf-8'))
import crash_guard  # noqa: F401
import json
import os
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import threading
import time
from api_actions import dispatch_post
from detailed_logger import log_error, log_event, log_http, log_step
from engine import LOGS, PROJECTS_ROOT, STATE, _fail_and_next, _find_global_next_task, _get_projects_tree, get_active_workers, get_project_dir, log, start_task_prompt
from nudge_guard import maybe_nudge, reset_nudge
from text_codec import fix_mojibake
from file_ops import CODE_EXTS
from git_export import build_project_zip
from net_beacon import start_tunnel_and_publish
from panel_ui import PANEL_HTML
from remote_bridge import DEVICE_FILE, PIN_HTML, is_allowed_req, try_bind_device
from i18n import t
from remote_screen import SCREEN_HTML, capture_jpeg
from task_watcher import scan_once, watch_loop

def _render_screen_btn() -> str:
    label = t("panel.screen_btn", "PC Screen")
    return f'<a href="/screen" style="position:fixed;right:14px;bottom:14px;z-index:9999;background:#238636;color:#fff;padding:10px 14px;border-radius:12px;text-decoration:none;font-weight:700;font-size:14px;box-shadow:0 4px 12px rgba(0,0,0,.5)">🖥️ {label}</a>'


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Dev-Token")
        self.send_header("Access-Control-Allow-Private-Network", "true")

    def _send_raw(self, raw_bytes: bytes, content_type: str, extra_headers: list[tuple[str, str]] | None = None):
        self.send_response(200)
        self._cors()
        for k, v in (extra_headers or []):
            self.send_header(k, v)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw_bytes)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(raw_bytes)

    def _json(self, obj: dict):
        raw = fix_mojibake(json.dumps(obj, ensure_ascii=False))
        self._send_raw(raw.encode("utf-8"), "application/json; charset=utf-8")

    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.send_header("Content-Length", "0"); self.send_header("Connection", "close"); self.end_headers()

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/favicon.ico":
            self.send_response(204); self.send_header("Content-Length", "0"); self.send_header("Connection", "close"); self.end_headers()
            return
        if path == "/manifest.json":
            dev = DEVICE_FILE.read_text("utf-8").strip() if DEVICE_FILE.exists() else ""
            self._json({"name": "AI Code Factory", "short_name": "AI Factory", "start_url": f"/panel?dev={dev}" if dev else "/panel", "display": "standalone", "background_color": "#0f1115", "theme_color": "#0f1115"})
            return

        if not is_allowed_req(self):
            self._send_raw(PIN_HTML.encode("utf-8"), "text/html; charset=utf-8")
            return
        qs = parse_qs(urlparse(self.path).query)
        pin_val = qs.get("pin", [""])[0]
        auth_hdr = [("Set-Cookie", f"auth={pin_val}; Path=/; Max-Age=31536000; SameSite=None; Secure")] if pin_val else None

        proj = get_project_dir()
        if path in ("/", "/panel"):
            html_src = str(PANEL_HTML)
            btn_html = _render_screen_btn()
            html = html_src.replace("</body>", btn_html + "</body>") if "</body>" in html_src else html_src + btn_html
            self._send_raw(html.encode("utf-8"), "text/html; charset=utf-8", auth_hdr)
        elif path == "/screen":
            self._send_raw(SCREEN_HTML.encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/api/tree":
            self._send_raw(_get_projects_tree().encode("utf-8"), "text/plain; charset=utf-8")
        elif path == "/api/shot":
            self._send_raw(capture_jpeg(), "image/jpeg")
        elif path == "/api/watcher":
            self._json(scan_once())
        elif path == "/api/zip":
            zdata = build_project_zip(proj)
            self.send_response(200); self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{proj.name}.zip"')
            self.send_header("Content-Length", str(len(zdata))); self.send_header("Connection", "close"); self.end_headers()
            self.wfile.write(zdata)
        elif path == "/api/state":
            PROJECTS_ROOT.mkdir(parents=True, exist_ok=True)
            skip = {".git", ".venv", "venv", "idea", ".idea", "__pycache__"}
            projs = [d.name for d in sorted(PROJECTS_ROOT.iterdir()) if d.is_dir() and d.name not in skip]
            if proj.name not in projs: projs.append(proj.name)
            files = [f.relative_to(proj).as_posix() for f in sorted(proj.rglob("*")) if f.is_file() and f.suffix in CODE_EXTS and ".backups" not in f.parts and f.name != "PROJECT_CONTEXT.txt"]
            tf = proj / "tasks.txt"
            self._json({"active": proj.name, "projects": projs, "files": files, "tasks": tf.read_text("utf-8") if tf.exists() else "", "paused": STATE["paused"], "current_task": STATE["current_task"], "manager_ans": STATE.get("manager_ans", ""), "workers": get_active_workers(), "watcher": scan_once(), "logs": LOGS[-40:]})
        else:
            self.send_response(404); self.send_header("Content-Length", "0"); self.send_header("Connection", "close"); self.end_headers()

    def do_POST(self):
        if urlparse(self.path).path == "/step":
            length = int(self.headers.get("Content-Length", 0))
            raw_in = fix_mojibake(self.rfile.read(length).decode("utf-8", errors="replace")) if length else ""
            data = json.loads(raw_in) if raw_in else {}
            from engine import handle_step, STATE, PROCESSED
            if data.get('action') == 'reset':
                PROCESSED.clear(); STATE['current_task'] = None; STATE['retries'] = 0; STATE['paused'] = False; STATE['manual_stop'] = False
                self._json({'ok': True, 'reset': True}); return
            for attempt in range(3):
                try:
                    self._json(handle_step(data))
                    return
                except Exception as exc:
                    if attempt == 2:
                        self._json({"ok": False, "error": str(exc)})
                        return
                    time.sleep(0.25 * (attempt + 1))
            return
        if not is_allowed_req(self):
            self.send_response(403); self.send_header("Content-Length", "0"); self.send_header("Connection", "close"); self.end_headers(); return
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        raw_in = fix_mojibake(self.rfile.read(length).decode("utf-8", errors="replace")) if length else ""
        data = json.loads(raw_in) if raw_in else {}
        try:
            self._json(dispatch_post(path, data, self))
        except Exception as exc:
            self._json({'ok': False, 'error': str(exc)})

    def log_message(self, *args): pass


STOP_FLAG = Path(__file__).parent / "STOP.flag"

def _auto_queue_loop() -> None:
    was_stopped = False
    while True:
        time.sleep(2)
        if STOP_FLAG.exists():
            if not was_stopped:
                was_stopped = True
                log_step("STATE -> обнаружен STOP.flag, автопилот переведён на паузу", also_print=False)
            STATE["paused"] = True
            STATE["current_task"] = None
            reset_nudge()
            continue
        if was_stopped:
            was_stopped = False
            log_step("STATE -> STOP.flag удалён, возобновление проверки очереди", also_print=False)
        if STATE.get("manual_stop"):
            continue
        try:
            base_proj = get_project_dir()
            cur_task = STATE.get("current_task")
            if not cur_task:
                if not STATE.get("paused") or STATE.get("idle_paused"):
                    nxt = _find_global_next_task(base_proj, switch_now=True)
                    if nxt:
                        STATE["paused"] = False
                        STATE["idle_paused"] = False
                        log("⚡ Автопилот обнаружил задачи при простое — пробуждение конвейера!")
            elif not STATE.get("paused"):
                nudge_res = maybe_nudge(cur_task)
                if isinstance(nudge_res, dict) and nudge_res.get("action") == "fail_task":
                    reason = str(nudge_res.get("reason") or "Превышен лимит пинков (3)")
                    log(f"⏭️ {reason} — перевод задачи в FAILED и переход к следующей")
                    reset_nudge()
                    _fail_and_next(base_proj, reason)
        except Exception as exc:
            log_error(f"Сбой в фоновом цикле _auto_queue_loop: {exc}", also_print=False)


def _is_port_8765_alive() -> bool:
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0", timeout=1.5) as resp:
            return resp.status == 200
    except Exception:
        return False


if __name__ == "__main__":
    import atexit
    import signal
    import sys
    import traceback

    _exit_reason = ["нормальное завершение процесса"]

    def _on_signal(signum, _frame):
        _exit_reason[0] = f"получен системный сигнал {signum}"
        sys.exit(0)

    for _sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(_sig, _on_signal)
        except Exception:
            pass

    atexit.register(lambda: log_event("INFO", f"Завершение работы сервера autopilot.py | Причина: {_exit_reason[0]}", also_print=False))

    if _is_port_8765_alive():
        _exit_reason[0] = "порт 8765 уже занят живым сервером AI Factory (выход дубликата)"
        sys.exit(0)

    ThreadingHTTPServer.allow_reuse_address = True
    ThreadingHTTPServer.handle_error = lambda self, req, addr: None
    p = get_project_dir()
    threading.Thread(target=watch_loop, daemon=True).start()
    threading.Thread(target=_auto_queue_loop, daemon=True).start()
    start_tunnel_and_publish(Path(__file__).parent, log)
    started_msg = t("autopilot.started", f"AI Factory v30 (Remote Screen Ready) started! http://localhost:8765/panel | Project: {p.name}")
    if "{proj}" in started_msg:
        started_msg = started_msg.replace("{proj}", p.name)
    log_event("INFO", f"Старт сервера HTTP 0.0.0.0:8765 (активный проект: {p.name})", project=p.name, also_print=False)
    log(f"🚀 {started_msg}")
    try:
        ThreadingHTTPServer(("0.0.0.0", 8765), Handler).serve_forever()
    except OSError as exc:
        if getattr(exc, "winerror", 0) == 10048 or getattr(exc, "errno", 0) in (98, 10048):
            _exit_reason[0] = f"WinError 10048 / Address already in use на порту 8765 ({exc})"
            sys.exit(0)
        _exit_reason[0] = f"OSError сервера: {exc}"
        log_error(f"Критическая ошибка сокета HTTPServer: {exc}", snippet=traceback.format_exc(), also_print=False)
        raise
    except Exception as exc:
        _exit_reason[0] = f"исключение {type(exc).__name__}: {exc}"
        log_error(f"Необработанное падение сервера autopilot.py: {exc}", snippet=traceback.format_exc(), also_print=False)
        raise
