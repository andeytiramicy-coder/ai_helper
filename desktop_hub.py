
# --- SAFE_STDIO_FIX ---
import os as _os, sys as _sys
for _sn in ('stdout', 'stderr'):
    try:
        getattr(_sys, _sn).write(' \b')
        getattr(_sys, _sn).flush()
    except Exception:
        setattr(_sys, _sn, open(_os.devnull, 'w', encoding='utf-8', errors='replace'))
# --- END_SAFE_STDIO_FIX ---
import os, sys
for _s in ('stdout', 'stderr'):
    try:
        getattr(sys, _s).write('')
    except Exception:
        setattr(sys, _s, open(os.devnull, 'w', encoding='utf-8'))
import crash_guard  # noqa: F401
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog

from i18n import t
from git_export import git_push_all_projects, git_push_repo
from ai_helper.static_web_runner import find_static_web_root, launch_static_web_project
from hub_runners import (
    HELPER_DIR,
    build_project_archive,
    build_twilight_jar,
    launch_godot_project,
    find_running_pids,
    kill_all_factory_processes,
    restart_ai_helper,
    spawn_logged_process,
    stop_all_autopilot_instances,
    stop_external_process,
    trigger_stop_signal,
)
from hub_ui import build_hub_widgets
from tracker_excel import (
    DEPARTMENTS,
    PROJECTS_ROOT,
    TRACKER_XLSX,
    delete_task_record,
    get_project_records,
    record_task_event,
    reset_task_record,
    sync_all_history,
)

ACTIVE_FILE = HELPER_DIR / "active_project.txt"
ENTRY_SCRIPTS = {"ai_helper": "core/autopilot.py", "lead_radar": "main.py", "builders_parser": "main.py", "Hunterjob": "app.py", "my_bot": "main.py", "wb_stocks_service": "main.py", "сайт": "main.py"}
CORE_SERVICES = {
    "autopilot": (t("svc.autopilot", "Autopilot"), "core/autopilot.py"),
    "watcher": (t("svc.watcher", "Watcher"), "core/task_watcher.py"),
    "bridge": (t("svc.bridge", "Mobile Bridge"), "remote_bridge.py"),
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
        build_hub_widgets(self, CORE_SERVICES)
        create_desktop_shortcut()
        self._close_legacy_mini_window()
        self.protocol("WM_DELETE_WINDOW", self._on_close_window)
        self.refresh_all()
        self.after(3000, self._auto_tick)

    def _on_close_window(self) -> None:
        try:
            self.stop_terminal_command()
        except Exception:
            pass
        for p in list(self.svc_procs.values()) + list(self.procs.values()):
            try:
                if p and p.poll() is None:
                    p.terminate()
            except Exception:
                pass
        try:
            trigger_stop_signal()
            stop_all_autopilot_instances(8765)
            kill_all_factory_processes()
        except Exception:
            pass
        try:
            self.quit()
            self.destroy()
        except Exception:
            pass
        os._exit(0)

    def _close_legacy_mini_window(self) -> None:
        try:
            ps = 'Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*mini_control.py*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }'
            subprocess.Popen(
                ["powershell", "-NoProfile", "-Command", ps],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            pass

    def _log(self, text: str) -> None:
        self.log_box.insert(tk.END, text if text.endswith("\n") else text + "\n")
        self.log_box.see(tk.END)

    def _ensure_log_visible(self) -> None:
        try:
            if self.state() == "iconic":
                self.deiconify()
            self.lift()
        except Exception:
            pass
        paned = getattr(self, "right_paned", None)
        if paned is not None:
            try:
                self.update_idletasks()
                if self.log_box.winfo_height() < 120:
                    total_h = paned.winfo_height()
                    if total_h > 260:
                        paned.sash_place(0, 0, max(160, total_h - 240))
            except Exception:
                pass
        self.log_box.see(tk.END)

    def _log_crash_diagnostic(self, title: str, proj_dir: Path, rc: int | None, crash_report: str | None) -> None:
        self._ensure_log_visible()
        file_val = t("crash.unknown_file", "unknown")
        line_val = "?"
        reason_val = t("crash.default_reason", "Process exited with code {rc}", rc=rc)
        if crash_report:
            for raw in crash_report.splitlines():
                if raw.startswith("Файл:") or raw.startswith("File:"):
                    parts = [p.strip() for p in raw.split("|")]
                    if parts:
                        file_val = parts[0].removeprefix("Файл:").removeprefix("File:").strip()
                    if len(parts) > 1 and (parts[1].startswith("Строка:") or parts[1].startswith("Line:")):
                        line_val = parts[1].removeprefix("Строка:").removeprefix("Line:").strip()
                elif raw.startswith("Суть ошибки:") or raw.startswith("Error:"):
                    reason_val = raw.removeprefix("Суть ошибки:").removeprefix("Error:").strip()
        banner = (
            f"\n{'!' * 64}\n"
            f"🚨 {t('crash.header', 'CRASH EXIT: {title} (code: {rc})', title=title, rc=rc)}\n"
            f"📁 {t('crash.folder', 'Project folder: {proj_dir}', proj_dir=proj_dir)}\n"
            f"📄 {t('crash.file', 'Broken file: {file_val}', file_val=file_val)}\n"
            f"📍 {t('crash.line', 'Line: {line_val}', line_val=line_val)}\n"
            f"💥 {t('crash.reason', 'Reason: {reason_val}', reason_val=reason_val)}\n"
            f"📝 {t('crash.full_report', 'Full report: {path}', path=proj_dir / 'crash_log.txt')}\n"
            f"{'!' * 64}\n"
        )
        self._log(banner)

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
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(self.term_proc.pid)],
                    capture_output=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except Exception:
                self.term_proc.terminate()
            self._log(f"⏹ {t('term.stopped', 'Terminal command forcefully stopped.')}")
    def copy_ai_system_prompt(self) -> None:
        prompt_text = (
            "Ты ИИ-разработчик в автономной фабрике кода AI Control Center (корень проектов: C:\\Projects).\n"
            "АРХИТЕКТУРА СИСТЕМЫ:\n"
            "1. Единая очередь задач хранится в C:\\Projects\\ai_helper\\tasks.txt. Каждая задача имеет префикс вида:\n"
            "   Проект: <ИмяПроекта> | <Описание задачи>\n"
            "2. Ключевые модули ядра (C:\\Projects\\ai_helper):\n"
            "   - autopilot.py — HTTP-сервер (порт 8765) и веб-панель;\n"
            "   - engine.py — оркестратор очереди, парсинг команд и автопереключение проектов;\n"
            "   - file_ops.py — чтение/запись/патчинг файлов с бэкапами в .backups/;\n"
            "   - desktop_hub.py / hub_ui.py / hub_runners.py — десктопный центр управления AI Control Center;\n"
            "   - tracker_excel.py — синхронизация задач в SQLite (tracker.db) и Excel (PROJECT_TRACKER.xlsx);\n"
            "   - task_watcher.py — фоновый аудит проектов и проверка синтаксиса;\n"
            "   - jar_builder.py — сборка Java/PaperMC плагинов (.jar) в C:\\Projects\\ready_plugins.\n"
            "3. Формат ответов для автопилота (строго 1 команда в блоке ```python ... ```):\n"
            "   - Чтение файла: === READ: путь/файл.ext ===\nпусто\n=== END ===\n"
            "   - Полная перезапись: === REPLACE_ALL: путь/файл.ext ===\nкод\n=== END ===\n"
            "   - Точечная правка: === PATCH: путь/файл.ext ===\n<<< FIND\nстарое\n=== REPLACE\nновое\n>>> END\n=== END ===\n"
            "   - Создание файла: === CREATE: путь/файл.ext ===\nкод\n=== END ===\n"
            "   - Массовое добавление задач в очередь: === ADD_TASKS: ai_helper ===\nПроект: Имя | Задача\n=== END ===\n"
            "   В конце каждого блока обязательно ставь === NEXT: дальше === (если будут ещё шаги) или === DONE === (если задача завершена)."
        )
        self.clipboard_clear()
        self.clipboard_append(prompt_text)
        self._log(f"🧠 {t('ai_prompt.copied', 'AI system instructions copied to clipboard!')}")

    def copy_log_to_clipboard(self) -> None:
        try:
            sel = self.log_box.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            sel = self.log_box.get("1.0", tk.END).strip()
        if sel:
            self.clipboard_clear()
            self.clipboard_append(sel)
            self._log(f"📋 {t('log.copied', 'Text copied to clipboard.')}")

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
            if rc == 0:
                extra = f" ({t('term.no_output', 'command returned no output')})" if not has_output else ""
                msg = f"✅ {t('term.success', 'Completed successfully (code 0, in {dt:.2f}s)', dt=dt)}{extra}"
            else:
                msg = f"❌ {t('term.error', 'Execution error (code {rc}, in {dt:.2f}s)', rc=rc, dt=dt)}"
            self.after(0, lambda m=msg: self._log(m))

        threading.Thread(target=_exec, daemon=True).start()

    def _is_service_alive(self, key: str) -> bool:
        if key in self.svc_procs and self.svc_procs[key].poll() is None:
            return True
        _, scr = CORE_SERVICES[key]
        return len(find_running_pids(scr)) > 0

    def _is_autopilot_running(self) -> bool:
        return self._is_service_alive("autopilot")

    def _is_factory_mode_project(self, proj: str) -> bool:
        return proj == "ai_helper" or self.current_dept == "Minecraft TwilightFox" or proj.startswith("Twilight")

    def _start_single_service(self, key: str) -> None:
        if self._is_service_alive(key):
            return
        lbl, scr = CORE_SERVICES[key]
        sp = HELPER_DIR / scr
        if not sp.exists():
            return
        self._log(f"🚀 {t('svc.starting', 'Starting [{lbl}]...', lbl=lbl)}")
        self.svc_procs[key] = spawn_logged_process(
            key,
            sp,
            f"{key}.log",
            lambda l: self.after(0, lambda x=l: self._log(x)),
            lambda rc, cr=None, k=key, lb=lbl: self.after(0, lambda: self._on_service_exit(k, lb, rc, cr)),
        )

    def _stop_single_service(self, key: str) -> None:
        lbl, scr = CORE_SERVICES[key]
        if key in self.svc_procs and self.svc_procs[key].poll() is None:
            try:
                self.svc_procs[key].terminate()
            except Exception:
                pass
        self.svc_procs.pop(key, None)
        stop_external_process(scr)
        self._log(f"⏹ {t('svc.stopped', 'Service [{lbl}] stopped.', lbl=lbl)}")

    def _schedule_stall_watchdog(self, delay_ms: int = 5000) -> None:
        if getattr(self, "_wd_job", None):
            try:
                self.after_cancel(self._wd_job)
            except Exception:
                pass
        self._wd_start_ts = __import__("time").time()
        self._wd_job = self.after(delay_ms, self._run_stall_watchdog)

    def _run_stall_watchdog(self) -> None:
        self._wd_job = None
        if (HELPER_DIR / "STOP.flag").exists():
            return
        pending_cnt = 0
        if PROJECTS_ROOT.exists():
            for tf in PROJECTS_ROOT.glob("*/tasks.txt"):
                if not tf.parent.name.startswith("."):
                    pending_cnt += sum(
                        1 for ln in tf.read_text("utf-8", errors="ignore").splitlines()
                        if ln.strip() and not ln.strip().startswith(("[DONE]", "[FAILED]", "[SKIPPED]", "#"))
                    )
        if pending_cnt == 0:
            return
        def _diag() -> None:
            import json
            import urllib.request
            from task_watcher import diagnose_stall_reason
            try:
                raw = urllib.request.urlopen("http://localhost:8765/api/state", timeout=2).read().decode("utf-8")
                st = json.loads(raw)
                logs = st.get("logs") or []
                recent_step = any(any(m in ln for m in ("Прочитан", "Сохранён", "Патч применён", "Переписан", "Выполнено")) for ln in logs[-4:])
                if recent_step and not st.get("paused"):
                    return
            except Exception:
                pass
            reason = diagnose_stall_reason()
            self.after(0, lambda: self._show_watchdog_alert(reason))

        threading.Thread(target=_diag, daemon=True).start()

    def _show_watchdog_alert(self, reason: str) -> None:
        self._log(f"\n🚨 {t('watchdog.alert', '[WATCHDOG] Pipeline did not start within 5s! Reason: {reason}', reason=reason)}")
        if hasattr(self, "lbl_factory_task"):
            self.lbl_factory_task.configure(text=f"🚨 {reason[:75]}", fg="#f87171")

    def set_factory_running(self, should_run: bool) -> None:
        if should_run:
            for k in CORE_SERVICES:
                self._start_single_service(k)
            self._schedule_stall_watchdog(5000)
        else:
            for k in CORE_SERVICES:
                self._stop_single_service(k)
        self._update_svc_btns()
        if getattr(self, "current_project", None) == "ai_helper": self.select_project("ai_helper", force=True)

    def _call_autopilot_api(self, endpoint: str, payload: dict | None = None) -> dict:
        import json
        import urllib.request
        url = f"http://localhost:8765/{endpoint}"
        body = json.dumps(payload or {}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json", "X-Dev-Token": "9517"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=4) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def reset_factory_step(self) -> None:
        self._log(f"🔄 {t('factory.resetting', 'Resetting step and restarting current task from scratch...')}")
        stop_f = HELPER_DIR / "STOP.flag"
        if stop_f.exists():
            try:
                stop_f.unlink()
            except Exception:
                pass

        def _do() -> None:
            import time
            for attempt in range(2):
                for _ in range(4):
                    try:
                        self._call_autopilot_api("/api/reset_task")
                        self._call_autopilot_api("/api/resume")
                        self.after(0, lambda: (self._update_svc_btns(), self._log(f"✅ {t('factory.reset_done', 'Task reset and restarted from scratch!')}")))
                        return
                    except Exception as e:
                        last_err = e
                        time.sleep(0.5)
                if attempt == 0:
                    self.after(0, lambda: self._log(f"⚠️ {t('factory.port_unresponsive', 'Port 8765 unresponsive — force restarting AI Factory services...')}"))
                    self.after(0, lambda: self.set_factory_running(False))
                    time.sleep(0.6)
                    self.after(0, lambda: self.set_factory_running(True))
                    time.sleep(1.8)
            self.after(0, lambda err=last_err: self._log(f"❌ {t('factory.start_failed', 'Failed to start autopilot (8765): {err}', err=err)}"))

        threading.Thread(target=_do, daemon=True).start()

    def restart_factory(self) -> None:
        self._log(f"🔄 {t('factory.restarting', 'Restarting AI Factory (all 3 services)...')}")
        self.set_factory_running(False)
        self.after(450, lambda: self.set_factory_running(True))
    def _update_svc_btns(self) -> None:
        ap_alive = self._is_autopilot_running()
        for k, (lbl, _) in CORE_SERVICES.items():
            alive = ap_alive if k == "autopilot" else self._is_service_alive(k)
            _sb = self.svc_btns.get(k)
            if _sb and _sb.winfo_exists():
                _sb.configure(text=f"🟢 {lbl}" if alive else f"⚪ {lbl}", bg="#15803d" if alive else "#334155")
        if hasattr(self, "btn_factory_toggle"):
            cur_p = Path(ACTIVE_FILE.read_text("utf-8").strip()).name if ACTIVE_FILE.exists() and ACTIVE_FILE.read_text("utf-8").strip() else self.current_project
            active_cnt = 0
            if PROJECTS_ROOT.exists():
                for tf in PROJECTS_ROOT.glob("*/tasks.txt"):
                    if not tf.parent.name.startswith("."):
                        active_cnt += sum(
                            1 for ln in tf.read_text("utf-8", errors="ignore").splitlines()
                            if ln.strip() and not ln.strip().startswith(("[DONE]", "[FAILED]", "[SKIPPED]", "#"))
                        )
            self.lbl_factory_proj.configure(text=f"Проект: {cur_p} | Задач: {active_cnt}")
            self.lbl_factory_state.configure(
                text="🟢 В РАБОТЕ" if ap_alive else "⚪ ОСТАНОВЛЕН",
                fg="#4ade80" if ap_alive else "#94a3b8",
            )
            self.btn_factory_toggle.configure(
                text="⏹ Стоп" if ap_alive else "▶ Запустить",
                bg="#dc2626" if ap_alive else "#16a34a",
            )
        if hasattr(self, "btn_proc") and self._is_factory_mode_project(self.current_project):
            self.btn_proc.configure(
                text="⏹ Стоп" if ap_alive else "🚀 Запустить",
                bg="#dc2626" if ap_alive else "#0d9488",
            )

    def _on_service_exit(self, key: str, lbl: str, rc: int | None, crash_report: str | None = None) -> None:
        self._update_svc_btns()
        if crash_report or rc not in (None, 0, -15, 1):
            self._log_crash_diagnostic(f"Служба [{lbl}]", HELPER_DIR, rc, crash_report)
            if not crash_report:
                lf = HELPER_DIR / f"{key}.log"
                tail = "\n".join(lf.read_text("utf-8", errors="ignore").splitlines()[-10:]) if lf.exists() else ""
                if tail:
                    self._log(tail)

    def toggle_core_service(self, key: str) -> None:
        if key == "autopilot":
            self.set_factory_running(not self._is_autopilot_running())
            return
        if self._is_service_alive(key):
            self._stop_single_service(key)
        else:
            self._start_single_service(key)
        self._update_svc_btns()

    def push_current_git(self) -> None:
        p = self.current_project
        threading.Thread(target=lambda: (self.after(0, lambda: self._log(f"📦 Commit & Push [{p}]...")), self.after(0, lambda r=git_push_repo(PROJECTS_ROOT / p): self._log(r))), daemon=True).start()

    def push_all_git(self) -> None:
        threading.Thread(target=lambda: (self.after(0, lambda: self._log("🚀 Массовый Commit & Push...")), self.after(0, lambda r=git_push_all_projects(PROJECTS_ROOT): self._log(r))), daemon=True).start()

    def select_department(self, dept: str) -> None:
        self.current_dept = dept
        for d, b in self.dept_btns.items():
            b.configure(bg="#2563eb" if d == dept else "#1e293b")
        self.proj_list.delete(0, tk.END)
        for p in DEPARTMENTS[dept]:
            self.proj_list.insert(tk.END, p)
        if DEPARTMENTS[dept]:
            self.proj_list.selection_set(0)
            self.select_project(DEPARTMENTS[dept][0], force=True)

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
        self.current_project = proj
        self.lbl_title.configure(text=f"📁 {proj} ({self.current_dept})")
        if hasattr(self, "scope_frame"):
            if proj == "ai_helper":
                if not self.scope_frame.winfo_ismapped():
                    self.scope_frame.pack(side=tk.LEFT, padx=(0, 8), before=self.status_combo)
            else:
                self.scope_frame.pack_forget()
        if hasattr(self, "lbl_term_cwd"):
            self.lbl_term_cwd.configure(text=f"PS {proj}>")
        is_java = self.current_dept == "Minecraft TwilightFox" or proj.startswith("Twilight")
        self.btn_build.configure(text="🔨 Собрать JAR" if is_java else "🗜 Собрать архив", bg="#d97706" if is_java else "#0284c7")
        if is_java:
            self.btn_proc.pack_forget()
            self.btn_restart_proc.pack_forget()
            if hasattr(self, "btn_build_all_jars") and not self.btn_build_all_jars.winfo_ismapped():
                self.btn_build_all_jars.pack(side=tk.LEFT, padx=5, after=self.btn_build)
            if hasattr(self, "btn_jar_log") and not self.btn_jar_log.winfo_ismapped():
                self.btn_jar_log.pack(side=tk.LEFT, padx=5, after=self.btn_build_all_jars)
        else:
            if hasattr(self, "btn_build_all_jars"):
                self.btn_build_all_jars.pack_forget()
            if hasattr(self, "btn_jar_log"):
                self.btn_jar_log.pack_forget()
            if not self.btn_proc.winfo_ismapped():
                self.btn_proc.pack(side=tk.LEFT, padx=5, before=self.btn_build)
            if not self.btn_restart_proc.winfo_ismapped():
                self.btn_restart_proc.pack(side=tk.LEFT, padx=5, before=self.btn_build)
            run = proj in self.procs and self.procs[proj].poll() is None
            self.btn_proc.configure(text="⏹ Стоп" if run else "🚀 Запустить", bg="#dc2626" if run else "#0d9488")
        include_all = (proj == "ai_helper" and self.scope_filter == "ALL")
        all_recs = get_project_records(proj, include_all=include_all)
        recs = all_recs if self.status_filter == "ALL" else [r for r in all_recs if r[1] == self.status_filter]
        snap = (proj, self.scope_filter, self.status_filter, tuple((r[0], r[1], r[4], r[6]) for r in recs))
        if not force and snap == self._last_snapshot:
            return
        self._last_snapshot = snap
        self.lbl_stat.configure(text=f"✅ Готово: {sum(r[1]=='ГОТОВО' for r in all_recs)} | ⏳ В очереди: {sum(r[1]=='В ОЧЕРЕДИ' for r in all_recs)} | ❌ Ошибок: {sum(r[1]=='ОШИБКА' for r in all_recs)}")
        sel_tid = str(self.tree.item(self.tree.selection()[0], "values")[0]) if self.tree.selection() else None
        self.tree.delete(*self.tree.get_children())
        target = None
        for r in recs:
            iid = self.tree.insert("", tk.END, values=(r[0], r[1], r[2], r[4], r[6]), tags=(r[1],))
            if sel_tid and str(r[0]) == sel_tid:
                target = iid
        if target:
            self.tree.selection_set(target)
        elif force:
            jl = PROJECTS_ROOT / proj / "jar_build.log"
            rl = PROJECTS_ROOT / proj / "run.log"
            self.log_box.delete("1.0", tk.END)
            if is_java and jl.exists():
                self.log_box.insert("1.0", f"--- {proj}/jar_build.log (последние 40 строк) ---\n" + "\n".join(jl.read_text("utf-8", errors="ignore").splitlines()[-40:]) + "\n")
                self.log_box.see(tk.END)
            elif rl.exists():
                self.log_box.insert("1.0", f"--- {proj}/run.log ---\n" + "\n".join(rl.read_text("utf-8", errors="ignore").splitlines()[-25:]) + "\n")
            elif recs:
                self._show_rec(recs[0])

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
        from hub_actions import retry_task_from_ui
        retry_task_from_ui(self, self.current_project, task)
        if hasattr(self, "set_factory_running"):
            self.set_factory_running(True)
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
        for task in tasks:
            delete_task_record(self.current_project, task)
            self._log(f"🗑 Задача удалена из [{self.current_project}]: {task}")
        sync_all_history()
        self.select_project(self.current_project, force=True)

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
        self.update_idletasks()
        dlg = tk.Toplevel(self)
        dlg.title(f"Новые задачи -> {self.current_project}")
        w, h = 540, 290
        x = self.winfo_rootx() + (self.winfo_width() - w) // 2
        y = self.winfo_rooty() + (self.winfo_height() - h) // 2
        dlg.geometry(f"{w}x{h}+{max(0, x)}+{max(0, y)}")
        dlg.configure(bg="#0f172a")
        dlg.transient(self)
        dlg.grab_set()

        tk.Label(dlg, text=f"Вставь задачу для {self.current_project} (каждая строка — отдельная задача):", bg="#0f172a", fg="#38bdf8", font=("Segoe UI", 10, "bold")).pack(anchor=tk.W, padx=12, pady=(10, 6))
        box = tk.Text(dlg, bg="#1e293b", fg="#f8fafc", insertbackground="#38bdf8", font=("Segoe UI", 10), relief=tk.FLAT, height=8, wrap=tk.WORD)
        box.pack(fill=tk.BOTH, expand=True, padx=12)
        box.focus_set()

        def _paste() -> None:
            try:
                box.insert(tk.INSERT, self.clipboard_get())
            except Exception:
                pass

        def _on_ctrl_key(e) -> str | None:
            if e.keycode == 86:
                _paste()
                return "break"
            return None

        box.bind("<Control-KeyPress>", _on_ctrl_key)

        def _save() -> None:
            raw_lines = [ln.strip() for ln in box.get("1.0", tk.END).splitlines() if ln.strip()]
            if raw_lines:
                tagged_lines = [
                    ln if ln.lower().startswith("проект:") else f"Проект: {self.current_project} | {ln}"
                    for ln in raw_lines
                ]
                unified_dir = PROJECTS_ROOT / "ai_helper"
                unified_dir.mkdir(parents=True, exist_ok=True)
                tf = unified_dir / "tasks.txt"
                old = tf.read_text("utf-8") if tf.exists() else ""
                tf.write_text(old + ("\n" if old and not old.endswith("\n") else "") + "\n".join(tagged_lines) + "\n", encoding="utf-8")
                for c in tagged_lines:
                    record_task_event(self.current_project, c, "В ОЧЕРЕДИ")
                sync_all_history()
                self.select_project(self.current_project, force=True)
            dlg.destroy()

        bar = tk.Frame(dlg, bg="#0f172a")
        bar.pack(fill=tk.X, padx=12, pady=10)
        tk.Button(bar, text="📋 Вставить из буфера", bg="#334155", fg="#fff", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=10, pady=5, cursor="hand2", command=_paste).pack(side=tk.LEFT)
        tk.Button(bar, text="✅ Добавить в очередь", bg="#16a34a", fg="#fff", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=12, pady=5, cursor="hand2", command=_save).pack(side=tk.RIGHT)

    def _is_proj_running(self, proj: str) -> bool:
        return proj in self.procs and self.procs[proj].poll() is None

    def _stop_proj_process(self, proj: str) -> None:
        if proj in self.procs and self.procs[proj].poll() is None:
            try:
                self.procs[proj].terminate()
            except Exception:
                pass
        target_pattern = ENTRY_SCRIPTS.get(proj, proj)
        stop_external_process(target_pattern)

    def _on_proc_exit(self, proj: str, rc: int | None, crash_report: str | None = None) -> None:
        self._log(f"⏹ [{proj}] завершён ({rc}).")
        if crash_report or rc not in (None, 0, -15):
            self._log_crash_diagnostic(f"Проект [{proj}]", PROJECTS_ROOT / proj, rc, crash_report)
        self.select_project(self.current_project, force=True)

    def _start_proj_process(self, proj: str) -> None:
        on_line = lambda l: self.after(0, lambda x=l: self._log(x)) if self.current_project == proj else None
        on_exit = lambda rc, cr=None, p=proj: self.after(0, lambda: self._on_proc_exit(p, rc, cr))
        if self.current_dept == "Игровой отдел":
            self._log(f"🎮 Запуск Godot для {proj}...")
            proc = launch_godot_project(proj, on_line, on_exit)
            if proc:
                self.procs[proj] = proc
            return
        proj_dir = PROJECTS_ROOT / proj
        sp = proj_dir / ENTRY_SCRIPTS.get(proj, "main.py")
        if not sp.exists():
            web_root = find_static_web_root(proj_dir)
            if web_root is not None:
                proc, port = launch_static_web_project(proj, web_root, proj_dir / "run.log", on_line, on_exit)
                self.procs[proj] = proc
                self._log(f"🌐 Запуск статического сайта [{proj}] ({web_root.name}/index.html) -> http://localhost:{port}")
                return
            messagebox.showwarning("Нет скрипта", f"Не найден: {sp}")
            return
        self._log(f"🚀 Запуск {sp.name} (лог: {proj}/run.log)...")
        self.procs[proj] = spawn_logged_process(proj, sp, "run.log", on_line, on_exit)

    def toggle_proc(self) -> None:
        proj = self.current_project
        if self._is_proj_running(proj):
            self._stop_proj_process(proj)
            self._log(f"⏹ [{proj}] остановлен.")
            self.select_project(proj, force=True)
            return
        self._start_proj_process(proj)
        self.select_project(proj, force=True)

    def restart_proc(self) -> None:
        proj = self.current_project
        self._log(f"🔄 Рестарт [{proj}]...")
        self._stop_proj_process(proj)
        self.after(300, lambda: (self._start_proj_process(proj), self.select_project(proj, force=True)))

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
        builder = HELPER_DIR / "jar_builder.py"
        if not builder.exists():
            self._log("❌ Файл jar_builder.py не найден.")
            return
        plugins = list(DEPARTMENTS.get("Minecraft TwilightFox", []))

        def _run_all() -> None:
            from datetime import datetime
            batch_id = f"JAR-{datetime.now().strftime('%H%M%S')}"
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            fin_stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            self.after(0, lambda: self._log(f"\n🚀 [{batch_id}] Пакетная сборка {len(plugins)} плагинов TwilightFox..."))
            ok_list: list[str] = []
            err_list: list[str] = []
            for idx, p in enumerate(plugins, 1):
                p_dir = PROJECTS_ROOT / p
                if not p_dir.exists():
                    continue
                item_id = f"{batch_id}-{idx:02d}"
                self.after(0, lambda name=p, bid=item_id: self._log(f"🔨 [{bid}] Сборка {name}..."))
                res = subprocess.run(
                    [sys.executable, str(builder), p],
                    cwd=str(HELPER_DIR),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                out = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
                ok = res.returncode == 0
                status_label = "ГОТОВО" if ok else "ОШИБКА"
                try:
                    with open(p_dir / "jar_build.log", "a", encoding="utf-8") as jf:
                        jf.write(f"\n=== [{item_id}] {stamp} | {p} | {status_label} ===\n{out}\n")
                except Exception:
                    pass
                if ok:
                    ok_list.append(p)
                    record_task_event(p, f"[{item_id}] Сборка JAR ({p})", "ГОТОВО", finished_at=fin_stamp)
                else:
                    err_list.append(p)
                    record_task_event(p, f"[{item_id}] Сборка JAR ({p})", "ОШИБКА", finished_at=fin_stamp, error_log=out[-2500:])
                    self.after(0, lambda name=p, bid=item_id, msg=out[-500:]: self._log(f"❌ [{bid}] Ошибка в {name}:\n{msg}"))
            sync_all_history()
            summary = f"\n📊 [{batch_id}] Итог сборки JAR: ✅ Успешно: {len(ok_list)} | ❌ С ошибками: {len(err_list)}"
            if err_list:
                summary += f" ({', '.join(err_list)})"
            self.after(0, lambda: (self._log(summary), self.select_project(self.current_project, force=True)))

        threading.Thread(target=_run_all, daemon=True).start()

    def restart_helper_app(self) -> None:
        self._log("🔄 Перезапуск AI Helper и всех фоновых служб...")
        threading.Thread(target=restart_ai_helper, daemon=True).start()

    def open_excel(self) -> None:
        sync_all_history()
        if TRACKER_XLSX.exists():
            os.startfile(str(TRACKER_XLSX))

    def refresh_all(self) -> None:
        sync_all_history()
        self._update_svc_btns()
        self.select_department(self.current_dept)
        if not (HELPER_DIR / "STOP.flag").exists():
            self._schedule_stall_watchdog(5000)

    def _auto_tick(self) -> None:
        try:
            sync_all_history()
            self._update_svc_btns()
            self.select_project(self.current_project, force=False)
        except Exception:
            pass
        self.after(3000, self._auto_tick)

    def run_factory_stress_test(self) -> None:
        from hub_actions import run_stress_test_action
        run_stress_test_action(self)

if __name__ == "__main__":
    AIControlCenter().mainloop()
