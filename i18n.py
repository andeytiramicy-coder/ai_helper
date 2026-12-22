import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "watcher_config.json"
LOCALES_DIR = BASE_DIR / "locales"
DEFAULT_LANG = "RU"
SUPPORTED_LANGS = ("RU", "EN", "ES", "PT")

_LOCALE_CACHE: dict[str, dict[str, str]] = {}


def _load_locale(lang: str) -> dict[str, str]:
    norm = str(lang).strip().upper()
    if norm in _LOCALE_CACHE:
        return _LOCALE_CACHE[norm]
    path = LOCALES_DIR / f"{norm.lower()}.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            _LOCALE_CACHE[norm] = {str(k): str(v) for k, v in data.items()}
            return _LOCALE_CACHE[norm]
    except Exception:
        pass
    return {}


def get_all_translations() -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for code in SUPPORTED_LANGS:
        for k, v in _load_locale(code).items():
            result.setdefault(k, {})[code] = v
    return result


def _read_config() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_config(data: dict) -> None:
    try:
        CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception:
        pass


def get_lang() -> str:
    lang = str(_read_config().get("language", DEFAULT_LANG)).strip().upper()
    return lang if lang in SUPPORTED_LANGS else DEFAULT_LANG


def set_lang(lang: str) -> str:
    norm = str(lang).strip().upper()
    if norm not in SUPPORTED_LANGS:
        norm = DEFAULT_LANG
    cfg = _read_config()
    cfg["language"] = norm
    _write_config(cfg)
    return norm


def toggle_lang() -> str:
    current = get_lang()
    idx = SUPPORTED_LANGS.index(current) if current in SUPPORTED_LANGS else 0
    next_lang = SUPPORTED_LANGS[(idx + 1) % len(SUPPORTED_LANGS)]
    return set_lang(next_lang)


def t(key: str, default: str | None = None) -> str:
    lang = get_lang()
    loc = _load_locale(lang)
    if key in loc and loc[key]:
        return loc[key]
    fallback = _load_locale(DEFAULT_LANG)
    if key in fallback and fallback[key]:
        return fallback[key]
    return default if default is not None else key

# --- Auto-patch: support **kwargs formatting in t() ---
_orig_t_wrapper = t
def t(key, default="", **kwargs):
    res = _orig_t_wrapper(key, default)
    if kwargs and isinstance(res, str):
        try:
            return res.format(**kwargs)
        except Exception:
            pass
    return res
