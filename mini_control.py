from pathlib import Path
import threading
import tkinter as tk
import webbrowser
from engine import STATE, get_project_dir, log

PAUSE_FLAG = Path(__file__).parent / "paused.flag"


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
        proj_name = get_project_dir().name
        lbl_proj.config(text=f"Проект: {proj_name}")
        if STATE["paused"]:
            lbl_state.config(text="⏸ ОСТАНОВЛЕН", fg="#f85149")
            btn_toggle.config(text="▶ Запустить", bg="#238636")
        else:
            lbl_state.config(text="🟢 РАБОТАЕТ", fg="#3fb950")
            btn_toggle.config(text="⏸ Стоп", bg="#da3633")
        root.after(400, tick)

    # При закрытии крестиком просто сворачиваем на панель задач, не убивая сервер
    root.protocol("WM_DELETE_WINDOW", root.iconify)
    tick()
    root.mainloop()


def start_control_window():
    sync_pause_file()
    threading.Thread(target=_run_window, daemon=True).start()
