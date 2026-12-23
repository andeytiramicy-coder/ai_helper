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
from engine import LOGS, PROJECTS_ROOT, STATE, _find_global_next_task, _get_projects_tree, get_active_workers, get_project_dir, log, start_task_prompt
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
            from engine import handle_step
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
        self._json(dispatch_post(path, data, self))

    def log_message(self, *args): pass


STOP_FLAG = Path(__file__).parent / "STOP.flag"

def _auto_queue_loop() -> None:
    while True:
        time.sleep(2)
        if STOP_FLAG.exists():
            STATE["paused"] = True
            STATE["current_task"] = None
            continue
        try:
            if not STATE.get("current_task") and not STATE.get("paused"):
                _find_global_next_task(get_project_dir())
        except Exception:
            pass


def _is_port_8765_alive() -> bool:
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0", timeout=1.5) as resp:
            return resp.status == 200
    except Exception:
        return False


if __name__ == "__main__":
    import sys
    if _is_port_8765_alive():
        sys.exit(0)
    ThreadingHTTPServer.allow_reuse_address = True
    p = get_project_dir()
    threading.Thread(target=watch_loop, daemon=True).start()
    threading.Thread(target=_auto_queue_loop, daemon=True).start()
    start_tunnel_and_publish(Path(__file__).parent, log)
    started_msg = t("autopilot.started", f"AI Factory v30 (Remote Screen Ready) started! http://localhost:8765/panel | Project: {p.name}")
    if "{proj}" in started_msg:
        started_msg = started_msg.replace("{proj}", p.name)
    log(f"🚀 {started_msg}")
    try:
        ThreadingHTTPServer(("0.0.0.0", 8765), Handler).serve_forever()
    except OSError as exc:
        if getattr(exc, "winerror", 0) == 10048 or getattr(exc, "errno", 0) in (98, 10048):
            sys.exit(0)
        raise
