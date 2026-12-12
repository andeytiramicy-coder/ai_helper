import os
import subprocess
import threading
import tkinter as tk
from pathlib import Path

from git_export import git_push_all_projects, git_push_repo
from hub_actions import (
    build_all_twilight_jars_action,
    is_proj_running,
    open_add_task_dialog,
    open_excel_action,
    run_stress_test_action,
    start_proj_process,
    stop_proj_process,
)
from hub_runners import (
    HELPER_DIR,
    build_project_archive,
    build_twilight_jar,
    clear_stop_signal,
    find_running_pids,
    restart_ai_helper,
    spawn_logged_process,
    stop_external_process,
)
from hub_ui import build_hub_widgets
from tracker_excel import (
    DEPARTMENTS,
    PROJECTS_ROOT,
    delete_task_record,
    get_project_records,
    reset_task_record,
    sync_all_history,
)

ACTIVE_FILE = HELPER_DIR / "active_project.txt"
CORE_SERVICES = {"autopilot": ("Автопилот", "autopilot.py"), "watcher": ("Наблюдатель", "task_watcher.py"), "bridge": ("Мобильный мост", "remote_bridge.py")}


def create_desktop_shortcut() -> None:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            val, _ = winreg.QueryValueEx(key, "Desktop")
            desktop = Path(os.path.expandvars(val))
        lnk = desktop / "AI Control Center.lnk"
        bat = HELPER_DIR / "Start_AI_Control_Center.bat"
        cmd = f'\$ws=New-Object -ComObject WScript.Shell;s=ws.CreateShortcut("{lnk}");s.TargetPath="bat";s.WorkingDirectory="{HELPER_DIR}";s.WindowStyle=7;s.Save()'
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
        self._last_polled_sig = None
        build_hub_widgets(self, CORE_SERVICES)
        self._sync_add_task_btn_visibility()
        create_desktop_shortcut()
        self.refresh_all()
        self._poll_autopilot_loop()

    def _sync_add_task_btn_visibility(self) -> None:
        is_helper = (self.current_project == "ai_helper")
        btn = getattr(self, "btn_add_task", None)
        if btn:
            if is_helper and not btn.winfo_ismapped():
                btn.pack(side=tk.LEFT, padx=(0, 5))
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
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.term_proc.pid)], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self._log("⏹ Команда терминала остановлена.")

    def copy_ai_system_prompt(self) -> None:
        self.clipboard_clear()
        self.clipboard_append("Ты ИИ-разработчик в автономной фабрике кода AI Control Center (C:\\Projects). Отвечай строго 1 командой в блоке ```python ... ```.")
        self._log("🧠 Системная инструкция скопирована!")

    def copy_log_to_clipboard(self) -> None:
        try:
            sel = self.log_box.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            sel = self.log_box.get("1.0", tk.END).strip()
        if sel:
            self.clipboard_clear()
            self.clipboard_append(sel)
            self._log("📋 Лог скопирован.")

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
            proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-Command", f"[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; {cmd}"],
                cwd=str(cwd), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            self.term_proc = proc
            if proc.stdout:
                for line in proc.stdout:
                    self.after(0, lambda l=line: self._log(l.rstrip("\n")))
            rc = proc.wait()
            if self.term_proc is proc:
                self.term_proc = None
            self.after(0, lambda: self._log(f"{'✅ Код 0' if rc == 0 else f'❌ Код {rc}'}"))

        threading.Thread(target=_exec, daemon=True).start()

def _call_autopilot_api(self, endpoint: str, payload: dict | None = None) -> dict | None:
        import json
        import urllib.request
        url = "http://127.0.0.1" + f":8765{endpoint}"
        try:
            if payload is not None:
                req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
            else:
                req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            return None

    def reset_factory_step(self) -> None:
        def _do() -> None:
            r1 = self._call_autopilot_api("/api/reset_task", {})
            r2 = self._call_autopilot_api("/api/resume", {})
            st = self._call_autopilot_api("/api/state")
            def _ui() -> None:
                self._log("🔄 Шаг автопилота сброшен, очередь запущена!" if (r1 or r2) else "⚠️ Автопилот не отвечает.")
                if st:
                    self._ap_state = st
                    self._svc_alive_cache["autopilot"] = True
                self._update_svc_btns()
            self.after(0, _ui)
        threading.Thread(target=_do, daemon=True).start()

    def _poll_autopilot_loop(self) -> None:
        def _worker() -> None:
            st = self._call_autopilot_api("/api/state")
            sig = (bool(st), st.get("active") if st else None, st.get("current_task") if st else None, st.get("paused") if st else None)
            changed = (self._last_polled_sig is not None and sig != self._last_polled_sig)
            self._last_polled_sig = sig
            if changed:
                try:
                    sync_all_history()
                except Exception:
                    pass
            def _apply() -> None:
                if st is not None:
                    self._ap_state = st
                    self._svc_alive_cache["autopilot"] = True
                else:
                    self._ap_state = {}
                    self._svc_alive_cache["autopilot"] = False
                self._update_svc_btns()
                if changed:
                    self.select_project(self.current_project)
            self.after(0, _apply)
        threading.Thread(target=_worker, daemon=True).start()
        self.after(2000, self._poll_autopilot_loop)

    def _check_service_alive_sync(self, key: str) -> bool:
        if key in self.svc_procs and self.svc_procs[key].poll() is None:
            return True
        if key in ("autopilot", "bridge"):
            import socket
            try:
                with socket.create_connection(("127.0.0.1", 8765 if key == "autopilot" else 8766), timeout=0.25):
                    return True
            except OSError:
                return False
        _, scr = CORE_SERVICES[key]
        return len(find_running_pids(scr)) > 0

    def _is_service_alive(self, key: str) -> bool:
        return (key in self.svc_procs and self.svc_procs[key].poll() is None) or self._svc_alive_cache.get(key, False)

    def _is_autopilot_running(self) -> bool:
        return self._is_service_alive("autopilot")

    def _is_factory_mode_project(self, proj: str) -> bool:
        return proj == "ai_helper" or self.current_dept == "Minecraft TwilightFox" or proj.startswith("Twilight")

    def _start_single_service(self, key: str) -> None:
        if self._is_service_alive(key):
            return
        lbl, scr = CORE_SERVICES[key]
        sp = HELPER_DIR / scr
        if sp.exists():
            self._log(f"🚀 Запуск [{lbl}]...")
            self.svc_procs[key] = spawn_logged_process(key, sp, f"{key}.log", lambda l: self.after(0, lambda x=l: self._log(x)), lambda rc: self.after(0, self._update_svc_btns))

    def _stop_single_service(self, key: str) -> None:
        lbl, scr = CORE_SERVICES[key]
        if key in self.svc_procs and self.svc_procs[key].poll() is None:
            try:
                self.svc_procs[key].terminate()
            except Exception:
                pass
        self.svc_procs.pop(key, None)
        stop_external_process(scr)
        self._log(f"⏹ Служба [{lbl}] остановлена.")

    def set_factory_running(self, should_run: bool) -> None:
        if should_run:
            clear_stop_signal()
            for k in CORE_SERVICES:
                self._start_single_service(k)
        else:
            for k in CORE_SERVICES:
                self._stop_single_service(k)
            self._ap_state = {}
            for k in CORE_SERVICES:
                self._svc_alive_cache[k] = False
        self._update_svc_btns()

    def restart_factory(self) -> None:
        self._log("🔄 Перезапуск AI Factory...")
        self.set_factory_running(False)
        self.after(450, lambda: self.set_factory_running(True))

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
            for r in get_project_records(self.current_project, include_all=True):
                if str(r[0]) == tid:
                    self._log(f"\n📌 ID #{r[0]} | {r[1]} | {r[3] or '-'} -> {r[4] or '-'}\nЗадача: {r[2]}\n{'-'*60}\n{r[6] or 'Ошибок нет.'}")
                    break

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
        self.log_box.insert("1.0", jl.read_text("utf-8", errors="ignore") if jl.exists() else f"ℹ️ Лог {proj}/jar_build.log не создан.\n")

    def build_artifact(self) -> None:
        proj = self.current_project
        fn = build_twilight_jar if proj.startswith("Twilight") else build_project_archive
        fn(proj, lambda m: self.after(0, lambda x=m: self._log(x)), lambda: self.after(0, lambda: self.select_project(proj, force=True)))

    def build_all_twilight_jars(self) -> None:
        build_all_twilight_jars_action(self)

    def run_factory_stress_test(self) -> None:
        run_stress_test_action(self)

    def restart_helper_app(self) -> None:
        self._log("🔄 Перезапуск AI Helper...")
        threading.Thread(target=restart_ai_helper, daemon=True).start()

    def open_excel(self) -> None:
        open_excel_action()

    def refresh_all(self) -> None:
        def _bg_refresh() -> None:
            try:
                sync_all_history()
                alive_map = {k: self._check_service_alive_sync(k) for k in CORE_SERVICES}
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
