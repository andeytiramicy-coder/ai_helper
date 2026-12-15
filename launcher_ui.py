import os
import threading
import tkinter as tk
from tkinter import filedialog, scrolledtext
from server_backend import MinecraftServerManager, PLUGINS_DIR, SERVER_DIR


class MCServerLauncherApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Minecraft PaperMC Dev Server")
        self.geometry("780x540")
        self.configure(bg="#0f172a")
        self.manager = MinecraftServerManager(self._append_log_threadsafe)
        self._build_ui()
        self._refresh_plugins_label()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        top = tk.Frame(self, bg="#1e293b", padx=12, pady=10)
        top.pack(fill=tk.X, padx=10, pady=(10, 6))

        tk.Label(
            top,
            text="⛏ Локальный тестовый сервер PaperMC (localhost:25565)",
            bg="#1e293b",
            fg="#38bdf8",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor=tk.W)

        self.lbl_plugins = tk.Label(
            top,
            text="Плагины: 0 шт.",
            bg="#1e293b",
            fg="#94a3b8",
            font=("Segoe UI", 9),
        )
        self.lbl_plugins.pack(anchor=tk.W, pady=(2, 8))

        btn_row = tk.Frame(top, bg="#1e293b")
        btn_row.pack(fill=tk.X)

        self.btn_start = tk.Button(
            btn_row,
            text="▶ Запустить сервер",
            bg="#16a34a",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._start_server,
        )
        self.btn_start.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_stop = tk.Button(
            btn_row,
            text="⏹ Остановить",
            bg="#dc2626",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=12,
            pady=6,
            cursor="hand2",
            command=self.manager.stop,
        )
        self.btn_stop.pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(
            btn_row,
            text="➕ Добавить .jar плагины",
            bg="#2563eb",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=10,
            pady=6,
            cursor="hand2",
            command=self._add_jars,
        ).pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(
            btn_row,
            text="📦 Подтянуть ready_plugins",
            bg="#d97706",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=10,
            pady=6,
            cursor="hand2",
            command=self._sync_ready,
        ).pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(
            btn_row,
            text="📂 Папка сервера",
            bg="#475569",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=10,
            pady=6,
            cursor="hand2",
            command=lambda: os.startfile(str(SERVER_DIR)),
        ).pack(side=tk.RIGHT)

        self.log_box = scrolledtext.ScrolledText(
            self,
            bg="#020617",
            fg="#e2e8f0",
            font=("Consolas", 9),
            relief=tk.FLAT,
            wrap=tk.WORD,
        )
        self.log_box.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)

        cmd_bar = tk.Frame(self, bg="#1e293b", padx=10, pady=8)
        cmd_bar.pack(fill=tk.X, padx=10, pady=(4, 10))

        tk.Label(cmd_bar, text="Консоль >", bg="#1e293b", fg="#38bdf8", font=("Consolas", 10, "bold")).pack(side=tk.LEFT, padx=(0, 6))
        self.cmd_entry = tk.Entry(cmd_bar, bg="#0f172a", fg="#ffffff", insertbackground="#38bdf8", font=("Consolas", 10), relief=tk.FLAT)
        self.cmd_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        self.cmd_entry.bind("<Return>", lambda _e: self._send_cmd())

        tk.Button(
            cmd_bar,
            text="Отправить",
            bg="#0284c7",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self._send_cmd,
        ).pack(side=tk.LEFT, padx=(6, 0))

    def _append_log_threadsafe(self, text: str) -> None:
        self.after(0, self._append_log, text)

    def _append_log(self, text: str) -> None:
        self.log_box.insert(tk.END, text)
        self.log_box.see(tk.END)

    def _refresh_plugins_label(self) -> None:
        jars = sorted(p.name for p in PLUGINS_DIR.glob("*.jar"))
        preview = ", ".join(jars[:6]) + ("..." if len(jars) > 6 else "")
        self.lbl_plugins.configure(text=f"Плагины в plugins/ ({len(jars)}): {preview or 'пусто'}")

    def _add_jars(self) -> None:
        files = filedialog.askopenfilenames(title="Выбери .jar плагины", filetypes=[("Minecraft Plugins", "*.jar")])
        if files:
            self.manager.add_plugins(list(files))
            self._refresh_plugins_label()

    def _sync_ready(self) -> None:
        self.manager.sync_ready_plugins()
        self._refresh_plugins_label()

    def _start_server(self) -> None:
        threading.Thread(target=self.manager.start, args=(2,), daemon=True).start()

    def _send_cmd(self) -> None:
        cmd = self.cmd_entry.get().strip()
        if cmd:
            self.cmd_entry.delete(0, tk.END)
            self.manager.send_command(cmd)

    def _on_close(self) -> None:
        if self.manager.is_running():
            self.manager.stop()
        self.destroy()


if __name__ == "__main__":
    MCServerLauncherApp().mainloop()
