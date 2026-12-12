import ctypes, time
from ctypes import wintypes

u32, k32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
u32.OpenClipboard.argtypes, u32.OpenClipboard.restype = [wintypes.HWND], wintypes.BOOL
u32.GetClipboardData.argtypes, u32.GetClipboardData.restype = [wintypes.UINT], wintypes.HANDLE
u32.SetClipboardData.argtypes, u32.SetClipboardData.restype = [wintypes.UINT, wintypes.HANDLE], wintypes.HANDLE
u32.GetForegroundWindow.restype = wintypes.HWND
u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
u32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
k32.GlobalAlloc.argtypes, k32.GlobalAlloc.restype = [wintypes.UINT, ctypes.c_size_t], wintypes.HGLOBAL
k32.GlobalLock.argtypes, k32.GlobalLock.restype = [wintypes.HGLOBAL], ctypes.c_void_p
k32.GlobalUnlock.argtypes, k32.GlobalUnlock.restype = [wintypes.HGLOBAL], wintypes.BOOL


def is_failsafe() -> bool:
    """Аварийная остановка: уведи мышку в самый левый верхний угол экрана (0, 0)."""
    pt = wintypes.POINT()
    u32.GetCursorPos(ctypes.byref(pt))
    return pt.x < 10 and pt.y < 10


def get_clip() -> str:
    if not u32.OpenClipboard(None): return ""
    try:
        h = u32.GetClipboardData(13)
        ptr = k32.GlobalLock(h) if h else None
        if not ptr: return ""
        try: return ctypes.wstring_at(ptr)
        finally: k32.GlobalUnlock(h)
    finally: u32.CloseClipboard()


def set_clip(text: str) -> None:
    if not u32.OpenClipboard(None): return
    try:
        u32.EmptyClipboard()
        data = text.encode("utf-16-le") + b"\x00\x00"
        h = k32.GlobalAlloc(0x0002, len(data))
        ptr = k32.GlobalLock(h) if h else None
        if ptr:
            ctypes.memmove(ptr, data, len(data))
            k32.GlobalUnlock(h)
            u32.SetClipboardData(13, h)
    finally: u32.CloseClipboard()


def _key(vk: int) -> None:
    scan = u32.MapVirtualKeyW(vk, 0)
    u32.keybd_event(vk, scan, 0, 0); time.sleep(0.03); u32.keybd_event(vk, scan, 0x0002, 0)


def _combo(mod: int, vk: int) -> None:
    u32.keybd_event(mod, 0, 0, 0); _key(vk); u32.keybd_event(mod, 0, 0x0002, 0)


def _click_win(hwnd: int, rx: float, bottom_px: int) -> None:
    r = wintypes.RECT()
    if hwnd and u32.GetWindowRect(hwnd, ctypes.byref(r)):
        cx = int(r.left + (r.right - r.left) * rx)
        cy = int(r.bottom - bottom_px)
    else:
        cx, cy = int(u32.GetSystemMetrics(0) * 0.2), int(u32.GetSystemMetrics(1) * 0.9)
    u32.SetCursorPos(cx, cy); time.sleep(0.04)
    u32.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.02); u32.mouse_event(0x0004, 0, 0, 0, 0)


def _grab_once(hwnd: int) -> str:
    _click_win(hwnd, 0.08, 260); time.sleep(0.06)
    _key(0x23); time.sleep(0.12)  # End (прокрутка в самый низ)
    set_clip("")
    _combo(0x11, 0x41); time.sleep(0.08)  # Ctrl+A
    _combo(0x11, 0x43); time.sleep(0.16)  # Ctrl+C
    _click_win(hwnd, 0.5, 85)
    return get_clip()


def is_still_generating(page_text: str) -> bool:
    """Проверяет индикаторы активной генерации в UI чата."""
    tail = page_text[-400:].lower()
    markers = ("остановить генерацию", "stop generating", "ии печатает", "thinking", "думает...")
    return any(m in tail for m in markers)


def read_browser_page(hwnd: int, stable_sec: float = 4.0, max_wait: float = 45.0) -> str:
    """Ждет завершения генерации и стабильности длины текста минимум 4 секунды подряд."""
    deadline = time.time() + max_wait
    last_text = _grab_once(hwnd)
    stable_since = time.time()
    while time.time() < deadline:
        if is_failsafe():
            break
        time.sleep(1.0)
        cur = _grab_once(hwnd)
        if not cur or cur != last_text or is_still_generating(cur):
            last_text = cur
            stable_since = time.time()
            continue
        if (time.time() - stable_since) >= stable_sec:
            return cur
    return last_text


def send_message(hwnd: int, text: str) -> None:
    """Сам вставляет команду/пинок в поле ввода чата и жмет Enter."""
    set_clip(text); time.sleep(0.06)
    _click_win(hwnd, 0.5, 85); time.sleep(0.08)
    _combo(0x11, 0x56); time.sleep(0.12)  # Ctrl+V
    _key(0x0D)  # Enter
    print(f"💬 Отправил в чат: {text}")
