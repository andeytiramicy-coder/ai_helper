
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
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HELPER_DIR = Path(__file__).parent
DEVICE_FILE = HELPER_DIR / "device_lock.txt"
PAIR_PIN = "9517"

PIN_HTML = """<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Вход в AI Factory</title><style>body{background:#0f1115;color:#e6edf3;font-family:system-ui;display:flex;justify-content:center;align-items:center;height:100vh;margin:0}
form{background:#161b22;border:1px solid #30363d;padding:24px;border-radius:12px;text-align:center;width:280px}
input,button{width:100%;box-sizing:border-box;padding:12px;margin-top:10px;border-radius:8px;border:1px solid #30363d;background:#0d1117;color:#fff;font-size:18px;text-align:center}
button{background:#238636;border:none;font-weight:700;cursor:pointer}</style></head>
<body><form method="GET" action="/panel"><h3>🔑 Вход в AI Factory</h3><input name="pin" type="password" inputmode="numeric" placeholder="Введите PIN" autofocus><button type="submit">Войти</button></form></body></html>"""


def is_local_req(handler) -> bool:
    proxy_headers = ("X-Forwarded-For", "X-Forwarded-Host", "Cf-Connecting-Ip")
    return not any(h in handler.headers for h in proxy_headers) and handler.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")


def is_allowed_req(handler) -> bool:
    if is_local_req(handler):
        return True
    qs = parse_qs(urlparse(handler.path).query)
    cookie = handler.headers.get("Cookie", "")
    hdr_dev = handler.headers.get("X-Dev-Token", "")
    return (
        f"auth={PAIR_PIN}" in cookie
        or qs.get("pin", [""])[0] == PAIR_PIN
        or qs.get("dev", [""])[0] == PAIR_PIN
        or hdr_dev == PAIR_PIN
    )


def try_bind_device(handler, log_fn) -> str | None:
    qs = parse_qs(urlparse(handler.path).query)
    if qs.get("pin", [""])[0] == PAIR_PIN:
        log_fn("🔓 Вход с телефона по PIN выполнен!")
        return PAIR_PIN
    return None

if __name__ == "__main__":
    import socket
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class _MobileBridgeHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if not is_allowed_req(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(PIN_HTML.encode("utf-8"))
                return
            try_bind_device(self, lambda m: print(f"[BRIDGE] {m}", flush=True))
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Set-Cookie", f"auth={PAIR_PIN}; Path=/")
            self.end_headers()
            body = "<html><body style='background:#0f172a;color:#38bdf8;font-family:sans-serif;padding:20px'><h2>📱 Мобильный мост AI Control Center активен</h2><p>Подключение по PIN подтверждено.</p></body></html>"
            self.wfile.write(body.encode("utf-8"))

        def log_message(self, format: str, *args) -> None:
            pass

    port = 8766
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        lan_ip = s.getsockname()[0]
    except Exception:
        lan_ip = "127.0.0.1"
    finally:
        s.close()

    print(f"📱 Мобильный мост запущен: http://{lan_ip}:{port} (PIN: {PAIR_PIN})", flush=True)
    server = ThreadingHTTPServer(("0.0.0.0", port), _MobileBridgeHandler)
    server.serve_forever()
