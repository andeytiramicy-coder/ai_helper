import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from hub_actions import (
    ENTRY_SCRIPTS,
    build_all_twilight_jars_action,
    is_proj_running,
    open_add_task_dialog,
    open_excel_action,
    run_stress_test_action,
    start_proj_process,
    stop_proj_process,
)
from hub_core import BaseControlCenter
from hub_runners import HELPER_DIR, build_project_archive, build_twilight_jar
from tracker_excel import PROJECTS_ROOT, delete_task_record, get_project_records, reset_task_record, sync_all_history

ENTRY_SCRIPTS["lead_radar"] = "main.py"


class AIControlCenter(BaseControlCenter):
    def on_term_ctrl_key(self, event) -> str | None:
        if event.state & 0x20000:
            return None
        if event.keycode == 86:
            try:
                self.term_entry.insert(tk.INSERT, self.clipboard_get())
            except Exception:
                pass
            return "break"
        if event.keycode == 67:
            self.term_entry.event_generate("<<Copy>>")
            return "break"
        if event.keycode == 65:
            self.term_entry.select_range(0, tk.END)
            self.term_entry.icursor(tk.END)
            return "break"
        return None

    def term_history_nav(self, delta: int) -> str:
        if not self.term_history:
            return "break"
        self.term_hist_idx = max(0, min(len(self.term_history), self.term_hist_idx + delta))
        self.term_entry.delete(0, tk.END)
        if self.term_hist_idx < len(self.term_history):
            self.term_entry.insert(0, self.term_history[self.term_hist_idx])
        return "break"

    def stop_terminal_command(self) -> None:
        if self.term_proc and self.term_proc.poll() is None:
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(self.term_proc.pid)],
                    capture_output=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except Exception:
                self.term_proc.terminate()
            self.term_proc = None
            self._log("⏹ Команда терминала принудительно остановлена.")

    def copy_ai_system_prompt(self) -> None:
        prompt_text = (
            "Ты ИИ-разработчик в автономной фабрике кода AI Control Center (корень проектов: C:\\Projects).\n"
            "1. Очередь задач: C:\\Projects\\ai_helper\\tasks.txt (формат: Проект: <Имя> | <Задача>).\n"
            "2. Формат ответа строго 1 команда в блоке ```python ... ``` с === END === и === DONE ===."
        )
        self.clipboard_clear()
        self.clipboard_append(prompt_text)
        self._log("🧠 Системная инструкция для ИИ скопирована!")

    def copy_log_to_clipboard(self) -> None:
        try:
            sel = self.log_box.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            sel = self.log_box.get("1.0", tk.END).strip()
        if sel:
            self.clipboard_clear()
            self.clipboard_append(sel)
            self._log("📋 Текст скопирован в буфер обмена.")

    def run_terminal_command(self) -> None:
        cmd = self.term_entry.get().strip()
        if not cmd:
            return
        self.term_entry.delete(0, tk.END)
        if not self.term_history or self.term_history[-1] != cmd:
            self.term_history.append(cmd)
        self.term_hist_idx = len(self.term_history)
        cwd = PROJECTS_ROOT / self.current_project
        cwd.mkdir(parents=True, exist_ok=True)
        self._log(f"\nPS {cwd}> {cmd}")

        def _exec() -> None:
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            venv_scripts = PROJECTS_ROOT / ".venv" / "Scripts"
            if venv_scripts.exists():
                env["PATH"] = f"{venv_scripts};{env.get('PATH', '')}"
            ps_full = f"[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; {cmd}"
            proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-Command", ps_full],
                cwd=str(cwd),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                env=env,
            )
            self.term_proc = proc
            if proc.stdout:
                for line in proc.stdout:
                    self.after(0, lambda l=line: self._log(l.rstrip("\n")))
            rc = proc.wait()
            if self.term_proc is proc:
                self.term_proc = None
            self.after(0, lambda: self._log(f"{'✅ Готово' if rc == 0 else '❌ Ошибка'} (код {rc})"))

        threading.Thread(target=_exec, daemon=True).start()
