import secrets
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
<body><form method="GET" action="/panel"><h3>🔒 Привязка iPhone</h3><input name="pin" type="password" inputmode="numeric" placeholder="Введите PIN" autofocus><button type="submit">Войти и привязать</button></form></body></html>"""


def start_public_tunnel(log_fn) -> None:
    pass


def is_local_req(handler) -> bool:
    proxy_headers = ("X-Forwarded-For", "X-Forwarded-Host", "Cf-Connecting-Ip")
    return not any(h in handler.headers for h in proxy_headers) and handler.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")


def is_allowed_req(handler) -> bool:
    if is_local_req(handler):
        return True
    if not DEVICE_FILE.exists():
        return False
    saved = DEVICE_FILE.read_text("utf-8").strip()
    qs = parse_qs(urlparse(handler.path).query)
    cookie = handler.headers.get("Cookie", "")
    hdr_dev = handler.headers.get("X-Dev-Token", "")
    return saved in (qs.get("dev", [""])[0], hdr_dev) or f"dev_id={saved}" in cookie


def try_bind_device(handler, log_fn) -> str | None:
    qs = parse_qs(urlparse(handler.path).query)
    if qs.get("pin", [""])[0] == PAIR_PIN:
        new_dev = DEVICE_FILE.read_text("utf-8").strip() if DEVICE_FILE.exists() else secrets.token_hex(32)
        if not new_dev:
            new_dev = secrets.token_hex(32)
        DEVICE_FILE.write_text(new_dev, encoding="utf-8")
        log_fn("🔒 iPhone авторизован по PIN!")
        return new_dev
    return None
