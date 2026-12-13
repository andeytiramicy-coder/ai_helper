import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog

from hub_core import ACTIVE_FILE, BaseControlCenter, CORE_SERVICES, ENTRY_SCRIPTS
from hub_runners import (
    HELPER_DIR,
    build_project_archive,
    build_twilight_jar,
    launch_godot_project,
    spawn_logged_process,
    stop_external_process,
)
from tracker_excel import PROJECTS_ROOT, TRACKER_XLSX, delete_task_record, reset_task_record, sync_all_history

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
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.term_proc.pid)], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except Exception:
                self.term_proc.terminate()
            self._log("⏹ Команда терминала принудительно остановлена.")

    def copy_ai_system_prompt(self) -> None:
        prompt_text = "Ты ИИ-разработчик в автономной фабрике кода AI Control Center (корень проектов: C:\\Projects)."
        self.clipboard_clear()
        self.clipboard_append(prompt_text)
        self._log("🧠 Системная инструкция для ИИ скопирована в буфер обмена!")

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
        if not self.term_history or self.term_history[-1] != cmd:
            self.term_history.append(cmd)
        self.term_hist_idx = len(self.term_history)
        self.term_entry.delete(0, tk.END)
        cwd = PROJECTS_ROOT / self.current_project
        cwd.mkdir(parents=True, exist_ok=True)
        self._log(f"\nPS {self.current_project}> {cmd}")

        def _exec() -> None:
            try:
                self.term_proc = subprocess.Popen(
                    ["powershell", "-NoProfile", "-Command", cmd],
                    cwd=str(cwd),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                if self.term_proc.stdout:
                    for line in self.term_proc.stdout:
                        self.after(0, lambda l=line: self._log(l.rstrip()))
                rc = self.term_proc.wait()
                self.after(0, lambda: self._log(f"[Код завершения: {rc}]"))
            except Exception as e:
                self.after(0, lambda: self._log(f"[Ошибка]: {e}"))

        threading.Thread(target=_exec, daemon=True).start()

    def set_scope_filter(self, scope: str) -> None:
        self.scope_filter = scope
        self.select_project(self.current_project, force=True)

    def set_status_filter(self, status: str) -> None:
        self.status_filter = status
        self.select_project(self.current_project, force=True)

    def open_project_folder(self) -> None:
        p = PROJECTS_ROOT / self.current_project
        p.mkdir(parents=True, exist_ok=True)
        os.startfile(str(p))

    def open_excel(self) -> None:
        sync_all_history()
        if TRACKER_XLSX.exists():
            os.startfile(str(TRACKER_XLSX))

    def add_task_dialog(self) -> None:
        txt = simpledialog.askstring("Новая задача", f"Задача для [{self.current_project}]:", parent=self)
        if not txt or not txt.strip():
            return
        tf = HELPER_DIR / "tasks.txt"
        prefix = f"Проект: {self.current_project} | " if self.current_project != "ai_helper" else ""
        line = prefix + txt.strip()
        existing = tf.read_text("utf-8") if tf.exists() else "# Очередь задач\n"
        tf.write_text(existing.rstrip("\n") + "\n" + line + "\n", encoding="utf-8")
        self._log(f"➕ Добавлена задача: {line}")
        self.refresh_all()

    def delete_selected_task(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
        if vals and messagebox.askyesno("Удалить", f"Удалить задачу #{vals[0]}?", parent=self):
            delete_task_record(int(vals[0]))
            self.refresh_all()

    def retry_selected_task(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
        if vals:
            reset_task_record(int(vals[0]))
            self.refresh_all()

    def start_project(self) -> None:
        proj = self.current_project
        if proj in CORE_SERVICES:
            self.start_service(proj)
            return
        pdir = PROJECTS_ROOT / proj
        entry = ENTRY_SCRIPTS.get(proj, "main.py")
        sp = pdir / entry
        if not sp.exists():
            self._log(f"⚠️ Не найден файл запуска: {sp}")
            return
        self._log(f"🚀 Запуск проекта [{proj}] ({entry})...")
        self.procs[proj] = spawn_logged_process(proj, sp, f"{proj}.log", lambda l: self.after(0, lambda x=l: self._log(x)))

    def stop_project(self) -> None:
        proj = self.current_project
        if proj in CORE_SERVICES:
            self.stop_service(proj)
            return
        pr = self.procs.pop(proj, None)
        if pr and pr.poll() is None:
            pr.terminate()
        stop_external_process(ENTRY_SCRIPTS.get(proj, "main.py"))
        self._log(f"⏹ Проект [{proj}] остановлен.")

    def start_all(self) -> None:
        for k in CORE_SERVICES:
            self.start_service(k)

    def build_jar_action(self) -> None:
        build_twilight_jar(self)

    def build_archive_action(self) -> None:
        build_project_archive(self)

    def _on_close(self) -> None:
        self.destroy()

if __name__ == "__main__":
    app = AIControlCenter()
    app.protocol("WM_DELETE_WINDOW", app._on_close)
    app.mainloop()
