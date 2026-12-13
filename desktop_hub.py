import os
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from hub_actions import (
    build_all_twilight_jars_action,
    is_proj_running,
    open_add_task_dialog,
    open_excel_action,
    run_stress_test_action,
    start_proj_process,
    stop_proj_process,
)
from hub_builders import build_project_archive, build_twilight_jar
from hub_runners import HELPER_DIR, restart_ai_helper
from hub_services import (
    CORE_SERVICES,
    check_service_alive_sync,
    poll_autopilot_loop,
    reset_factory_step_action,
    start_single_service,
    stop_single_service,
)
from hub_ui import build_hub_widgets
from hub_views import push_git_view, select_department_view, select_project_view, update_svc_btns_view
from tracker_excel import (
    DEPARTMENTS,
    PROJECTS_ROOT,
    delete_task_record,
    get_project_records,
    reset_task_record,
    sync_all_history,
)

def create_desktop_shortcut() -> None:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            val, _ = winreg.QueryValueEx(key, "Desktop")
            desktop = Path(os.path.expandvars(val))
        lnk = desktop / "AI Control Center.lnk"
        bat = HELPER_DIR / "Start_AI_Control_Center.bat"
        cmd = f'\$ws=New-Object -ComObject WScript.Shell;\(s=\)ws.CreateShortcut("{lnk}");\(s.TargetPath="{bat}";\)s.WorkingDirectory="{HELPER_DIR}";\(s.WindowStyle=7;\)s.Save()'
        subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True)
    except Exception:
        pass

class AIControlCenter(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("AI Control Center")
        self.geometry("1220x750")
        self.configure(bg="#0f172a")
        self.procs: dict[str, subprocess.Popen] = {}
        self.svc_procs: dict[str, subprocess.Popen] = {}
        self.term_proc: subprocess.Popen | None = None
        self.term_history: list[str] = []
        self.term_hist_idx: int = 0
        self.current_dept = list(DEPARTMENTS.keys())[0]
        self.current_project = DEPARTMENTS[self.current_dept][0]
        self.scope_filter = "ALL"
        self.status_filter = "ALL"
        self._last_snapshot = None
        self._svc_alive_cache: dict[str, bool] = {k: False for k in CORE_SERVICES}
        self._ap_state: dict = {}
        build_hub_widgets(self, CORE_SERVICES)
        self._sync_add_task_btn_visibility()
        create_desktop_shortcut()
        self.refresh_all()
        poll_autopilot_loop(self)

    def _sync_add_task_btn_visibility(self) -> None:
        is_helper = (self.current_project == "ai_helper")
        for attr, pad in (("btn_add_task", (0, 5)), ("btn_stress_test", 5)):
            btn = getattr(self, attr, None)
            if not btn:
                continue
            if is_helper and not btn.winfo_ismapped():
                btn.pack(side=tk.LEFT, padx=pad)
            elif not is_helper:
                btn.pack_forget()

    def _log(self, text: str) -> None:
        self.log_box.insert(tk.END, text if text.endswith("\n") else text + "\n")
        self.log_box.see(tk.END)

    def clear_log(self) -> None:
        self.log_box.delete("1.0", tk.END)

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
        prompt_text = (
            "Ты ИИ-разработчик в автономной фабрике кода AI Control Center (корень проектов: C:\\Projects).\n"
            "АРХИТЕКТУРА СИСТЕМЫ:\n"
            "1. Единая очередь задач хранится в C:\\Projects\\ai_helper\\tasks.txt. Каждая задача имеет префикс вида:\n"
            "   Проект: <ИмяПроекта> | <Описание задачи>\n"
            "2. Формат ответов для автопилота (строго 1 команда в блоке ```python ... ```):\n"
            "   === READ / CREATE / REPLACE_ALL / APPEND / PATCH / ADD_TASKS ===\n"
            "   В конце каждого блока ставь === NEXT: дальше === или === DONE ===."
        )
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
        self.term_entry.delete(0, tk.END)
        if not self.term_history or self.term_history[-1] != cmd:
            self.term_history.append(cmd)
        self.term_hist_idx = len(self.term_history)
        cwd = PROJECTS_ROOT / self.current_project
        cwd.mkdir(parents=True, exist_ok=True)
        self._log(f"\nPS {cwd}> {cmd}")

        def _exec() -> None:
            import time
            t0 = time.perf_counter()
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
            has_output = False
            if proc.stdout:
                for line in proc.stdout:
                    has_output = True
                    self.after(0, lambda l=line: self._log(l.rstrip("\n")))
            rc = proc.wait()
            dt = time.perf_counter() - t0
            if self.term_proc is proc:
                self.term_proc = None
            msg = f"✅ Выполнено успешно (код 0, за {dt:.2f}с)" if rc == 0 else f"❌ Ошибка выполнения (код {rc}, за {dt:.2f}с)"
            self.after(0, lambda m=msg: self._log(m))

        threading.Thread(target=_exec, daemon=True).start()

    def _is_service_alive(self, key: str) -> bool:
        if key in self.svc_procs and self.svc_procs[key].poll() is None:
            return True
        return self._svc_alive_cache.get(key, False)

    def _is_autopilot_running(self) -> bool:
        return self._is_service_alive("autopilot")

    def _is_factory_mode_project(self, proj: str) -> bool:
        return proj == "ai_helper" or self.current_dept == "Minecraft TwilightFox" or proj.startswith("Twilight")

    def set_factory_running(self, should_run: bool) -> None:
        for k in CORE_SERVICES:
            if should_run:
                start_single_service(self, k)
            else:
                stop_single_service(self, k)
        self._update_svc_btns()

    def reset_factory_step(self) -> None:
        reset_factory_step_action(self)

    def restart_factory(self) -> None:
        self._log("🔄 Перезапуск AI Factory (все 3 службы)...")
        self.set_factory_running(False)
        self.after(450, lambda: self.set_factory_running(True))

    def _update_svc_btns(self) -> None:
        update_svc_btns_view(self, CORE_SERVICES)

    def _on_service_exit(self, key: str, lbl: str, rc: int | None) -> None:
        self._update_svc_btns()
        if rc not in (None, 0, -15, 1):
            lf = HELPER_DIR / f"{key}.log"
            tail = "\n".join(lf.read_text("utf-8", errors="ignore").splitlines()[-10:]) if lf.exists() else ""
            self._log(f"❌ Служба [{lbl}] упала (код {rc}):\n{tail}")

    def toggle_core_service(self, key: str) -> None:
        if key == "autopilot":
            self.set_factory_running(not self._is_autopilot_running())
            return
        if self._is_service_alive(key):
            stop_single_service(self, key)
        else:
            start_single_service(self, key)
        self._update_svc_btns()

    def push_current_git(self) -> None:
        push_git_view(self, push_all=False)

    def push_all_git(self) -> None:
        push_git_view(self, push_all=True)

    def select_department(self, dept: str) -> None:
        select_department_view(self, dept)

    def set_scope_filter(self, scope: str) -> None:
        self.scope_filter = scope
        if hasattr(self, "scope_btns"):
            for k, b in self.scope_btns.items():
                b.configure(bg="#2563eb" if k == scope else "#334155")
        self.select_project(self.current_project, force=True)

    def set_status_filter(self, status: str) -> None:
        self.status_filter = status
        if hasattr(self, "status_btns"):
            for k, b in self.status_btns.items():
                b.configure(bg="#2563eb" if k == status else "#334155")
        self.select_project(self.current_project, force=True)

    def select_project(self, proj: str, force: bool = False) -> None:
        select_project_view(self, proj, force=force)

def _is_proj_running(self, proj: str) -> bool:
        return is_proj_running(self, proj)

    def _get_selected_task_text(self) -> str | None:
        sel = self.tree.selection()
        if not sel:
            return None
        vals = self.tree.item(sel[0], "values")
        return str(vals[2]) if len(vals) > 2 else None

    def show_tree_menu(self, event) -> None:
        row_id = self.tree.identify_row(event.y)
        if row_id:
            self.tree.selection_set(row_id)
            self.tree_menu.tk_popup(event.x_root, event.y_root)

    def retry_selected_task(self) -> None:
        task = self._get_selected_task_text()
        if not task:
            return
        reset_task_record(self.current_project, task)
        sync_all_history()
        self.select_project(self.current_project, force=True)
        self._log(f"🔄 Задача возвращена в очередь [{self.current_project}]: {task}")

    def delete_selected_task(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        items = list(sel)
        tasks = [str(self.tree.item(iid, "values")[2]) for iid in items if len(self.tree.item(iid, "values")) > 2]
        if not tasks:
            return
        for iid in items:
            self.tree.delete(iid)
        proj = self.current_project
        for task in tasks:
            self._log(f"🗑 Задача удалена из [{proj}]: {task}")

        def _bg_del() -> None:
            for t in tasks:
                delete_task_record(proj, t)
            sync_all_history()
            self.after(0, lambda: self.select_project(self.current_project, force=True))

        threading.Thread(target=_bg_del, daemon=True).start()

    def copy_selected_task(self) -> None:
        task = self._get_selected_task_text()
        if task:
            self.clipboard_clear()
            self.clipboard_append(task)
            self._log("📋 Текст задачи скопирован в буфер.")

    def on_row_sel(self, _e=None) -> None:
        sel = self.tree.selection()
        if sel:
            tid = str(self.tree.item(sel[0], "values")[0])
            for r in get_project_records(self.current_project):
                if str(r[0]) == tid:
                    self._show_rec(r)
                    break

    def _show_rec(self, r: tuple) -> None:
        self._log(f"\n📌 ID #{r[0]} | {r[1]} | {r[3] or '-'} -> {r[4] or '-'}\nЗадача: {r[2]}\n{'-'*60}\n{r[6] or 'Ошибок нет.'}")

    def add_task(self) -> None:
        open_add_task_dialog(self)

    def toggle_proc(self) -> None:
        proj = self.current_project
        if self._is_factory_mode_project(proj):
            self.set_factory_running(not self._is_autopilot_running())
            self.select_project(proj, force=True)
            return
        if is_proj_running(self, proj):
            stop_proj_process(self, proj)
            self._log(f"⏹ [{proj}] остановлен.")
        else:
            start_proj_process(self, proj)
        self.select_project(proj, force=True)

    def restart_proc(self) -> None:
        proj = self.current_project
        if self._is_factory_mode_project(proj):
            self.restart_factory()
            return
        self._log(f"🔄 Рестарт [{proj}]...")
        stop_proj_process(self, proj)
        self.after(300, lambda: (start_proj_process(self, proj), self.select_project(proj, force=True)))

    def show_jar_build_log(self) -> None:
        proj = self.current_project
        jl = PROJECTS_ROOT / proj / "jar_build.log"
        self.log_box.delete("1.0", tk.END)
        if not jl.exists():
            self.log_box.insert("1.0", f"ℹ️ Лог сборки {proj}/jar_build.log ещё не создан. Нажми «🔨 Собрать JAR».\n")
            return
        self.log_box.insert("1.0", f"=== ПОЛНЫЙ ЛОГ СБОРКИ {proj}/jar_build.log ===\n" + jl.read_text("utf-8", errors="ignore") + "\n")
        self.log_box.see(tk.END)

    def build_artifact(self) -> None:
        proj = self.current_project
        fn = build_twilight_jar if proj.startswith("Twilight") else build_project_archive
        fn(proj, lambda m: self.after(0, lambda x=m: self._log(x)), lambda: self.after(0, lambda: self.select_project(proj, force=True)))

    def build_all_twilight_jars(self) -> None:
        build_all_twilight_jars_action(self)

    def run_factory_stress_test(self) -> None:
        run_stress_test_action(self)

    def restart_helper_app(self) -> None:
        self._log("🔄 Перезапуск AI Helper и всех фоновых служб...")
        threading.Thread(target=restart_ai_helper, daemon=True).start()

    def open_excel(self) -> None:
        open_excel_action()

    def refresh_all(self) -> None:
        def _bg_refresh() -> None:
            try:
                sync_all_history()
                alive_map = {k: check_service_alive_sync(self, k) for k in CORE_SERVICES}
                def _apply_ui() -> None:
                    self._svc_alive_cache.update(alive_map)
                    self._update_svc_btns()
                    self.select_department(self.current_dept)
                self.after(0, _apply_ui)
            except Exception:
                pass
        threading.Thread(target=_bg_refresh, daemon=True).start()

if __name__ == "__main__":
    AIControlCenter().mainloop()
