import ctypes
from ctypes import wintypes
import re, subprocess, time
from pathlib import Path

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.GetForegroundWindow.restype = wintypes.HWND
u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
u32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def is_failsafe() -> bool:
    pt = wintypes.POINT()
    u32.GetCursorPos(ctypes.byref(pt))
    return pt.x < 10 and pt.y < 10


def _key(vk: int) -> None:
    scan = u32.MapVirtualKeyW(vk, 0)
    u32.keybd_event(vk, scan, 0, 0); time.sleep(0.03); u32.keybd_event(vk, scan, 0x0002, 0)


def _combo(mod: int, vk: int) -> None:
    u32.keybd_event(mod, 0, 0, 0); _key(vk); u32.keybd_event(mod, 0, 0x0002, 0)


def _click_win(hwnd: int, rx: float, ry: float, bottom_px: int = 0) -> None:
    r = wintypes.RECT()
    if hwnd and u32.GetWindowRect(hwnd, ctypes.byref(r)):
        cx = int(r.left + (r.right - r.left) * rx)
        cy = int(r.bottom - bottom_px) if bottom_px else int(r.top + (r.bottom - r.top) * ry)
    else:
        cx, cy = int(u32.GetSystemMetrics(0) * 0.2), int(u32.GetSystemMetrics(1) * 0.9)
    u32.SetCursorPos(cx, cy); time.sleep(0.04)
    u32.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.02); u32.mouse_event(0x0004, 0, 0, 0, 0)


def grab_page_text(get_clip_fn, set_clip_fn) -> str:
    bw = u32.GetForegroundWindow()
    _click_win(bw, 0.08, 0.0, 260); time.sleep(0.06); _key(0x23); time.sleep(0.12)
    set_clip_fn(""); _combo(0x11, 0x41); time.sleep(0.06); _combo(0x11, 0x43); time.sleep(0.1)
    _click_win(bw, 0.5, 0.0, 85)
    return get_clip_fn()


def send_to_chat(text: str, set_clip_fn) -> None:
    bw = u32.GetForegroundWindow()
    time.sleep(0.25); set_clip_fn(text); time.sleep(0.06)
    _click_win(bw, 0.5, 0.0, 85); time.sleep(0.08); _combo(0x11, 0x56); time.sleep(0.12); _key(0x0D)
    print(f"💬 Отправлено в чат: {text}")


def _find_godot_hwnd() -> int:
    found = []
    def cb(hwnd, _):
        if u32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            u32.GetWindowTextW(hwnd, buf, 256)
            if "Godot" in buf.value and "Swordtest" in buf.value: found.append(hwnd)
        return True
    u32.EnumWindows(WNDENUMPROC(cb), 0)
    return found[0] if found else 0


def launch_game(project_dir: Path) -> None:
    hwnd = _find_godot_hwnd()
    if hwnd:
        _key(0x12); u32.ShowWindow(hwnd, 9); u32.SetForegroundWindow(hwnd); time.sleep(0.15)
        _click_win(hwnd, 0.5, 0.06); time.sleep(0.15); _key(0x77); time.sleep(0.25); _key(0x74)
        print("🎮 Переключился на Godot и нажал F5!"); return
    for fname in ("_godot_paths.txt", "_godot_dir.txt", "_run.bat"):
        f = project_dir / fname
        if f.exists():
            txt = f.read_bytes().replace(b"\x00", b"").decode("utf-8", errors="ignore")
            for m in re.findall(r'[A-Za-z]:[\\/][^"\'\r\n]+?\.exe', txt, re.I):
                if "godot" in m.lower() and Path(m).exists():
                    subprocess.Popen([m, "--path", str(project_dir)], cwd=str(project_dir))
                    print(f"🎮 Запустил Godot: {m}"); return
    print("⚠️ Не нашёл окно Godot и путь к exe. Запусти F5 вручную!")
