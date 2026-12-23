import re

MOJIBAKE_RE = re.compile(r"(?:Р[А-Яа-яЁё]|С[А-Яа-яЁё]|вЂ|в„)")

def fix_mojibake(text: str) -> str:
    """Исправляет двойную перекодировку UTF-8 <-> CP1251 при наличии маркеров."""
    if not text or not MOJIBAKE_RE.search(text):
        return text
    cur = text
    for _ in range(2):
        try:
            fixed = cur.encode("cp1251").decode("utf-8")
            if fixed == cur:
                break
            cur = fixed
            if not MOJIBAKE_RE.search(cur):
                break
        except Exception:
            break
    return cur
