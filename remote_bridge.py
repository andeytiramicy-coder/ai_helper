import secrets
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HELPER_DIR = Path(__file__).parent
DEVICE_FILE = HELPER_DIR / "device_lock.txt"
PIN_FILE = HELPER_DIR / "session_pin.txt"


def _init_session() -> tuple[str, str]:
    pin = str(secrets.randbelow(900000) + 100000)
    token = secrets.token_hex(24)
    PIN_FILE.write_text(pin, encoding="utf-8")
    DEVICE_FILE.write_text(token, encoding="utf-8")
    return pin, token


SESSION_PIN, SESSION_TOKEN = _init_session()

PIN_HTML = """<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Вход в AI Factory</title><style>body{background:#0f1115;color:#e6edf3;font-family:system-ui;display:flex;justify-content:center;align-items:center;height:100vh;margin:0}
form{background:#161b22;border:1px solid #30363d;padding:24px;border-radius:12px;text-align:center;width:280px}
input,button{width:100%;box-sizing:border-box;padding:12px;margin-top:10px;border-radius:8px;border:1px solid #30363d;background:#0d1117;color:#fff;font-size:18px;text-align:center}
button{background:#238636;border:none;font-weight:700;cursor:pointer}</style></head>
<body><form method="GET" action="/panel"><h3>🔑 Вход по паролю</h3><input name="pin" type="password" inputmode="numeric" placeholder="Введите 6-значный PIN" autofocus><button type="submit">Войти</button></form></body></html>"""


def get_session_pin() -> str:
    return PIN_FILE.read_text("utf-8").strip() if PIN_FILE.exists() else SESSION_PIN


def is_local_req(handler) -> bool:
    proxy_headers = ("X-Forwarded-For", "X-Forwarded-Host", "Cf-Connecting-Ip")
    return not any(h in handler.headers for h in proxy_headers) and handler.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")


def is_allowed_req(handler) -> bool:
    if is_local_req(handler):
        return True
    saved = DEVICE_FILE.read_text("utf-8").strip() if DEVICE_FILE.exists() else SESSION_TOKEN
    qs = parse_qs(urlparse(handler.path).query)
    cookie = handler.headers.get("Cookie", "")
    hdr_dev = handler.headers.get("X-Dev-Token", "")
    return saved in (qs.get("dev", [""])[0], hdr_dev) or f"dev_id={saved}" in cookie


def try_bind_device(handler, log_fn) -> str | None:
    qs = parse_qs(urlparse(handler.path).query)
    if qs.get("pin", [""])[0] == get_session_pin():
        token = DEVICE_FILE.read_text("utf-8").strip() if DEVICE_FILE.exists() else SESSION_TOKEN
        log_fn("🔓 Вход с телефона по сессионному паролю выполнен!")
        return token
    return None
