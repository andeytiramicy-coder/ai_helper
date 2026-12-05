import ctypes
from ctypes import wintypes
import re, shutil, time
from pathlib import Path
from ai_helper._archive.bot_actions import send_to_chat, launch_game

PROJECT_DIR = Path(r"C:\Projects\Swordtest")
IGNORE_DIRS = {".godot", ".git", "_backups", ".backup"}
MAX_LINES = 150

u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
u32.OpenClipboard.argtypes, u32.OpenClipboard.restype = [wintypes.HWND], wintypes.BOOL
u32.GetClipboardData.argtypes, u32.GetClipboardData.restype = [wintypes.UINT], wintypes.HANDLE
u32.SetClipboardData.argtypes, u32.SetClipboardData.restype = [wintypes.UINT, wintypes.HANDLE], wintypes.HANDLE
k32.GlobalAlloc.argtypes, k32.GlobalAlloc.restype = [wintypes.UINT, ctypes.c_size_t], wintypes.HGLOBAL
k32.GlobalLock.argtypes, k32.GlobalLock.restype = [wintypes.HGLOBAL], ctypes.c_void_p
k32.GlobalUnlock.argtypes, k32.GlobalUnlock.restype = [wintypes.HGLOBAL], wintypes.BOOL


def get_clip() -> str:
    if not u32.OpenClipboard(None):
        return ""
    try:
        h = u32.GetClipboardData(13)
        ptr = k32.GlobalLock(h) if h else None
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            k32.GlobalUnlock(h)
    finally:
        u32.CloseClipboard()


def set_clip(text: str) -> None:
    if not u32.OpenClipboard(None):
        return
    try:
        u32.EmptyClipboard()
        data = text.encode("utf-16-le") + b"\x00\x00"
        h = k32.GlobalAlloc(0x0002, len(data))
        ptr = k32.GlobalLock(h) if h else None
        if ptr:
            ctypes.memmove(ptr, data, len(data))
            k32.GlobalUnlock(h)
            u32.SetClipboardData(13, h)
    finally:
        u32.CloseClipboard()


def _get_gd_files() -> list[Path]:
    return [f for f in sorted(PROJECT_DIR.rglob("*.gd")) if not any(p in IGNORE_DIRS for p in f.parts)]


def build_index() -> str:
    lines = [f"- {f.relative_to(PROJECT_DIR).as_posix()} ({len(f.read_text('utf-8').splitlines())} строк)" for f in _get_gd_files()]
    hdr = f"ПРАВИЛО ДЛЯ ИИ: строго 1 файл за ответ, максимум {MAX_LINES} строк кода! Если код длиннее — вынеси часть в новый отдельный скрипт.\nЕсли нужен код конкретных файлов — напиши: CMD: READ файл1.gd файл2.gd\n\nСТРУКТУРА ПРОЕКТА:\n"
    return hdr + "\n".join(lines)


def build_all(only_names: list[str] | None = None) -> int:
    files = _get_gd_files()
    if only_names:
        wanted = {n.strip().lower() for n in only_names}
        files = [f for f in files if f.name.lower() in wanted or f.relative_to(PROJECT_DIR).as_posix().lower() in wanted]
    blocks = [f"=== READ: {f.relative_to(PROJECT_DIR).as_posix()} ===\n{f.read_text('utf-8')}\n=== END ===" for f in files]
    hdr = f"ПРАВИЛО ДЛЯ ИИ: строго 1 файл за ответ, максимум {MAX_LINES} строк кода! Если код длиннее — вынеси часть в новый отдельный скрипт.\n\n"
    (PROJECT_DIR / "all_code.txt").write_text(hdr + "\n\n".join(blocks), encoding="utf-8")
    return len(blocks)


def process(raw: str) -> str:
    norm = raw.replace("\r\n", "\n")
    if re.search(r"===\s*(CREATE|UPDATE|DELETE):", norm) and "=== END ===" not in norm:
        return "TRUNCATED"
    pat = re.compile(r"===\s*(CREATE|UPDATE|DELETE):\s*([^|\n]+?)(?:\s*\|\s*(.+?))?\s*===\s*\n(.*?)\n===\s*END\s*===", re.DOTALL)
    matches = pat.findall(norm)
    if not matches:
        return ""
    for act, rel, _, code in matches:
        clean = re.sub(r"^```[a-zA-Z]*\n|```$", "", code.strip()).strip()
        if len(clean.splitlines()) > MAX_LINES:
            return f"TOO_LONG:{len(clean.splitlines())}"
        tgt = PROJECT_DIR / rel.strip()
        if act == "DELETE" and tgt.exists():
            shutil.copy2(tgt, tgt.with_suffix(tgt.suffix + ".bak"))
            tgt.unlink()
            continue
        tgt.parent.mkdir(parents=True, exist_ok=True)
        if tgt.exists():
            shutil.copy2(tgt, tgt.with_suffix(tgt.suffix + ".bak"))
        tgt.write_text(clean + "\n", encoding="utf-8")
        print(f"✏️ {act}: {rel.strip()}")
    build_all()
    nm = re.search(r"===\s*NEXT:\s*(.+?)\s*===", norm)
    return "NEXT" if (nm and "дальше" in nm.group(1).lower()) else "DONE"


def main() -> None:
    print(f"🤖 Бот запущен ({build_all()} файлов, лимит {MAX_LINES} строк). Жду команду...")
    last = get_clip()
    while True:
        time.sleep(0.35)
        cur = get_clip()
        if cur == last or not cur.strip():
            continue
        last = cur
        cmd = cur.strip()
        if cmd == "CMD: LIST":
            set_clip(build_index())
            last = get_clip()
            print("📋 Скопировал оглавление проекта!")
            continue
        if cmd.startswith("CMD: READ"):
            names = cmd[9:].replace(",", " ").split()
            cnt = build_all(names if names else None)
            set_clip((PROJECT_DIR / "all_code.txt").read_text("utf-8"))
            last = get_clip()
            print(f"📦 Упаковал {cnt} файлов!")
            continue
        st = process(cur)
        if st == "TRUNCATED":
            send_to_chat(f"Код обрезался! Вынеси часть логики в новый отдельный скрипт (до {MAX_LINES} строк) и пришли заново.", set_clip)
        elif st.startswith("TOO_LONG:"):
            lines = st.split(":")[1]
            send_to_chat(f"Слишком длинно ({lines} строк)! Вынеси часть логики в новый отдельный скрипт (максимум {MAX_LINES} строк) и пришли заново.", set_clip)
        elif st == "NEXT":
            send_to_chat(f"дальше (строго 1 файл, максимум {MAX_LINES} строк!)", set_clip)
        elif st == "DONE":
            launch_game(PROJECT_DIR)
        last = get_clip()


if __name__ == "__main__":
    main()
