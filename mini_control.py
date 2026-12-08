import ctypes
from pathlib import Path
import threading
import tkinter as tk
import webbrowser
from engine import STATE, get_next_task, get_project_dir, log

PAUSE_FLAG = Path(__file__).parent / "paused.flag"
_WINDOW_MUTEX = None


def _acquire_window_mutex() -> bool:
    global _WINDOW_MUTEX
    if _WINDOW_MUTEX is not None:
        return True
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = k32.CreateMutexW(None, False, "Local\\AIFactoryMiniControlMutex")
    if not handle or ctypes.get_last_error() == 183:
        if handle:
            k32.CloseHandle(handle)
        return False
    _WINDOW_MUTEX = handle
    return True


def sync_pause_file():
    if PAUSE_FLAG.exists() and not STATE["paused"]:
        STATE["paused"] = True
    elif not PAUSE_FLAG.exists() and STATE["paused"]:
        STATE["paused"] = False


def set_paused(val: bool):
    STATE["paused"] = val
    if val:
        PAUSE_FLAG.write_text("1", encoding="utf-8")
        log("⏸ ПАУЗА (включена через мини-окно)")
    else:
        if PAUSE_FLAG.exists():
            PAUSE_FLAG.unlink()
        log("▶️ ЗАПУСК (возобновлено через мини-окно)")


def _run_window():
    root = tk.Tk()
    root.title("AI Factory")
    root.geometry("250x132+20+20")
    root.attributes("-topmost", True)
    root.resizable(False, False)
    root.configure(bg="#0f1115")

    lbl_proj = tk.Label(
        root,
        text="",
        bg="#0f1115",
        fg="#8b949e",
        font=("Segoe UI", 9),
    )
    lbl_proj.pack(pady=(8, 0))

    lbl_state = tk.Label(
        root,
        text="",
        bg="#0f1115",
        fg="#3fb950",
        font=("Segoe UI", 11, "bold"),
    )
    lbl_state.pack(pady=(2, 8))

    btn_row = tk.Frame(root, bg="#0f1115")
    btn_row.pack(fill="x", padx=12)

    btn_toggle = tk.Button(
        btn_row,
        text="",
        command=lambda: set_paused(not STATE["paused"]),
        font=("Segoe UI", 10, "bold"),
        fg="#ffffff",
        relief="flat",
        cursor="hand2",
        pady=6,
    )
    btn_toggle.pack(side="left", fill="x", expand=True, padx=(0, 6))

    btn_web = tk.Button(
        btn_row,
        text="🌐",
        command=lambda: webbrowser.open("http://localhost:8765/panel"),
        bg="#21262d",
        fg="#e6edf3",
        font=("Segoe UI", 10, "bold"),
        relief="flat",
        cursor="hand2",
        width=3,
        pady=6,
    )
    btn_web.pack(side="right")

    def tick():
        proj = get_project_dir()
        lbl_proj.config(text=f"Проект: {proj.name}")
        has_work = bool(STATE.get("current_task") or get_next_task(proj))
        if STATE["paused"]:
            lbl_state.config(text="⏸ ОСТАНОВЛЕН", fg="#f85149")
            btn_toggle.config(text="▶ Запустить", bg="#238636")
        elif has_work:
            lbl_state.config(text="⚡ ВЫПОЛНЯЕТ ЗАДАЧУ", fg="#58a6ff")
            btn_toggle.config(text="⏸ Стоп", bg="#da3633")
        else:
            lbl_state.config(text="✅ ВСЁ ГОТОВО", fg="#3fb950")
            btn_toggle.config(text="⏸ Стоп", bg="#da3633")
        root.after(400, tick)

    # При закрытии крестиком просто сворачиваем на панель задач, не убивая сервер
    root.protocol("WM_DELETE_WINDOW", root.iconify)
    tick()
    root.mainloop()


def start_control_window():
    sync_pause_file()
    if not _acquire_window_mutex():
        return
    threading.Thread(target=_run_window, daemon=True).start()
