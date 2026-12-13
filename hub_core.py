import os
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from hub_runners import HELPER_DIR, restart_ai_helper, spawn_logged_process, stop_external_process
from hub_services import (
    CORE_SERVICES,
    call_autopilot_api,
    check_service_alive_sync,
    poll_autopilot_loop,
    reset_factory_step_action,
    start_single_service,
    stop_single_service,
)
from hub_ui import build_hub_widgets
from hub_views import push_git_view, select_department_view, select_project_view, update_svc_btns_view
from tracker_excel import DEPARTMENTS, PROJECTS_ROOT, sync_all_history

ACTIVE_FILE = HELPER_DIR / "active_project.txt"
ENTRY_SCRIPTS = {
    "ai_helper": "autopilot.py",
    "builders_parser": "main.py",
    "Hunterjob": "app.py",
    "my_bot": "main.py",
    "wb_stocks_service": "main.py",
    "сайт": "main.py",
    "verblume-v2": "main.py",
}

def create_desktop_shortcut() -> None:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            val, _ = winreg.QueryValueEx(key, "Desktop")
            desktop = Path(os.path.expandvars(val))
        lnk = desktop / "AI Control Center.lnk"
        bat = HELPER_DIR / "Start_AI_Control_Center.bat"
        cmd = f'$ws=New-Object -ComObject WScript.Shell;$s=$ws.CreateShortcut("{lnk}");$s.TargetPath="{bat}";$s.WorkingDirectory="{HELPER_DIR}";$s.WindowStyle=7;$s.Save()'
        subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True)
    except Exception:
        pass

class BaseControlCenter(tk.Tk):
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
        self._bg_busy = False
        build_hub_widgets(self, CORE_SERVICES)
        self._sync_add_task_btn_visibility()
        create_desktop_shortcut()
        self._close_legacy_mini_window()
        self.refresh_all()
        poll_autopilot_loop(self)

    def _sync_add_task_btn_visibility(self) -> None:
        is_helper = (self.current_project == "ai_helper")
        for attr, pad in (("btn_add_task", (0, 5)), ("btn_stress_test", 5)):
            btn = getattr(self, attr, None)
            if not btn:
                continue
            if is_helper:
                if not btn.winfo_ismapped():
                    btn.pack(side=tk.LEFT, padx=pad)
            else:
                btn.pack_forget()

    def _close_legacy_mini_window(self) -> None:
        try:
            ps = 'Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*mini_control.py*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }'
            subprocess.Popen(["powershell", "-NoProfile", "-Command", ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:
            pass

    def _log(self, text: str) -> None:
        self.log_box.insert(tk.END, text if text.endswith("\n") else text + "\n")
        self.log_box.see(tk.END)

    def clear_log(self) -> None:
        self.log_box.delete("1.0", tk.END)

    def _is_service_alive(self, key: str) -> bool:
        return check_service_alive_sync(self, key)

    def _update_svc_btns(self) -> None:
        update_svc_btns_view(self, CORE_SERVICES)

    def start_service(self, key: str) -> None:
        start_single_service(self, key)
        self._update_svc_btns()

    def stop_service(self, key: str) -> None:
        stop_single_service(self, key)
        self._update_svc_btns()

    def _on_service_exit(self, key: str, lbl: str, rc: int) -> None:
        self._svc_alive_cache[key] = False
        self._update_svc_btns()
        self._log(f"⏹ Служба [{lbl}] завершилась (код {rc}).")

    def reset_factory_step(self) -> None:
        reset_factory_step_action(self)

    def select_department(self, dept: str) -> None:
        select_department_view(self, dept, DEPARTMENTS)

    def select_project(self, project: str, force: bool = True) -> None:
        select_project_view(self, project, force=force)
        self._sync_add_task_btn_visibility()

    def refresh_all(self) -> None:
        if self._bg_busy:
            return
        self._bg_busy = True
        def _bg() -> None:
            try:
                sync_all_history()
            except Exception:
                pass
            alive = {k: self._is_service_alive(k) for k in CORE_SERVICES}
            st = call_autopilot_api("/api/state") if alive.get("autopilot") else None
            def _ui() -> None:
                self._bg_busy = False
                self._svc_alive_cache = alive
                if st:
                    self._ap_state = st
                self._update_svc_btns()
                self.select_project(self.current_project, force=True)
            self.after(0, _ui)
        threading.Thread(target=_bg, daemon=True).start()

    def push_git(self) -> None:
        push_git_view(self)

    def restart_helper_app(self) -> None:
        restart_ai_helper(self.procs, self.svc_procs, self.destroy)
