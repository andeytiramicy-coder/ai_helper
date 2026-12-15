import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog

from hub_views import push_git_view, select_department_view, select_project_view, update_svc_btns_view
from hub_runners import (
    HELPER_DIR,
    build_project_archive,
    build_twilight_jar,
    launch_godot_project,
    find_running_pids,
    restart_ai_helper,
    spawn_logged_process,
    stop_external_process,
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
ENTRY_SCRIPTS = {"ai_helper": "autopilot.py", "builders_parser": "main.py", "Hunterjob": "app.py", "mc_server_launcher": "launcher_ui.py", "my_bot": "main.py", "wb_stocks_service": "main.py", "сайт": "main.py", "verblume-v2": "main.py"}
CORE_SERVICES = {"autopilot": ("Автопилот", "autopilot.py"), "watcher": ("Наблюдатель", "task_watcher.py"), "bridge": ("Мобильный мост", "remote_bridge.py")}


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
        self._svc_alive_cache: dict[str, bool] = {k: False for k in CORE_SERVICES}
        self._ap_state: dict = {}
        self._bg_busy = False
        build_hub_widgets(self, CORE_SERVICES)
        self._sync_add_task_btn_visibility()
        create_desktop_shortcut()
        self._close_legacy_mini_window()
        self.refresh_all()
        self._poll_autopilot_loop()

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
            self.term_proc = None
            self._log("⏹ Команда терминала принудительно остановлена.")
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
            if rc == 0:
                extra = " (команда не вернула текста)" if not has_output else ""
                msg = f"✅ Выполнено успешно (код 0, за {dt:.2f}с){extra}"
            else:
                msg = f"❌ Ошибка выполнения (код {rc}, за {dt:.2f}с)"
            self.after(0, lambda m=msg: self._log(m))

        threading.Thread(target=_exec, daemon=True).start()

    def _check_service_alive_sync(self, key: str) -> bool:
        if key in self.svc_procs and self.svc_procs[key].poll() is None:
            return True
        if key in ("autopilot", "bridge"):
            import socket
            port = 8765 if key == "autopilot" else 8766
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                    return True
            except OSError:
                return False
        if key == "watcher":
            import json
            sf = HELPER_DIR / "watcher_status.json"
            if sf.exists():
                try:
                    pid = int(json.loads(sf.read_text("utf-8")).get("pid") or 0)
                    if pid > 0:
                        os.kill(pid, 0)
                        return True
                except Exception:
                    pass
            return False
        _, scr = CORE_SERVICES[key]
        return len(find_running_pids(scr)) > 0

    def _is_service_alive(self, key: str) -> bool:
        if key in self.svc_procs and self.svc_procs[key].poll() is None:
            return True
        return self._svc_alive_cache.get(key, False)

    def _is_autopilot_running(self) -> bool:
        return self._is_service_alive("autopilot")

    def _is_factory_mode_project(self, proj: str) -> bool:
        return proj == "ai_helper" or (self.current_dept == "Minecraft TwilightFox" and proj != "mc_server_launcher") or proj.startswith("Twilight")

    def _start_single_service(self, key: str) -> None:
        if self._is_service_alive(key):
            return
        lbl, scr = CORE_SERVICES[key]
        sp = HELPER_DIR / scr
        if not sp.exists():
            return
        self._log(f"🚀 Запуск [{lbl}]...")
        self.svc_procs[key] = spawn_logged_process(
            key,
            sp,
            f"{key}.log",
            lambda l: self.after(0, lambda x=l: self._log(x)),
            lambda rc, k=key, lb=lbl: self.after(0, lambda: self._on_service_exit(k, lb, rc)),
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
        self._log(f"⏹ Служба [{lbl}] остановлена.")

    def set_factory_running(self, should_run: bool) -> None:
        if should_run:
            for k in CORE_SERVICES:
                self._start_single_service(k)
        else:
            for k in CORE_SERVICES:
                self._stop_single_service(k)
        self._update_svc_btns()

    def _call_autopilot_api(self, endpoint: str, payload: dict | None = None) -> dict | None:
        import json
        import urllib.request
        url = f"http://127.0.0.1:8765{endpoint}"
        try:
            if payload is not None:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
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
                if r1 or r2:
                    self._log("🔄 Шаг автопилота сброшен, очередь запущена!")
                else:
                    self._log("⚠️ Автопилот не отвечает (нажми «▶ Запустить»).")
                if st:
                    self._ap_state = st
                    self._svc_alive_cache["autopilot"] = True
                self._update_svc_btns()
            self.after(0, _ui)
        threading.Thread(target=_do, daemon=True).start()

    def _poll_autopilot_loop(self) -> None:
        def _worker() -> None:
            st = self._call_autopilot_api("/api/state")
            def _apply() -> None:
                if st is not None:
                    self._ap_state = st
                    self._svc_alive_cache["autopilot"] = True
                else:
                    self._ap_state = {}
                    self._svc_alive_cache["autopilot"] = False
                self._update_svc_btns()
            self.after(0, _apply)
        threading.Thread(target=_worker, daemon=True).start()
        self.after(2000, self._poll_autopilot_loop)

    def restart_factory(self) -> None:
        self._log("🔄 Перезапуск AI Factory (все 3 службы)...")
        self.set_factory_running(False)
        self.after(450, lambda: self.set_factory_running(True))

    def _update_svc_btns(self) -> None:
        ap_alive = self._is_autopilot_running()
        for k, (lbl, _) in CORE_SERVICES.items():
            alive = ap_alive if k == "autopilot" else self._is_service_alive(k)
            self.svc_btns[k].configure(text=f"🟢 {lbl}" if alive else f"⚪ {lbl}", bg="#15803d" if alive else "#334155")
        if hasattr(self, "btn_factory_toggle"):
            st = self._ap_state or {}
            cur_p = st.get("active") or (Path(ACTIVE_FILE.read_text("utf-8").strip()).name if ACTIVE_FILE.exists() and ACTIVE_FILE.read_text("utf-8").strip() else self.current_project)
            cur_t = st.get("current_task") or ""
            paused = bool(st.get("paused"))
            active_cnt = 0
            if PROJECTS_ROOT.exists():
                for tf in PROJECTS_ROOT.glob("*/tasks.txt"):
                    if not tf.parent.name.startswith("."):
                        active_cnt += sum(
                            1 for ln in tf.read_text("utf-8", errors="ignore").splitlines()
                            if ln.strip() and not ln.strip().startswith(("[DONE]", "[FAILED]", "[SKIPPED]", "#"))
                        )
            self.lbl_factory_proj.configure(text=f"Проект: {cur_p} | Задач: {active_cnt}")
            if hasattr(self, "lbl_factory_task"):
                short_t = (cur_t[:68] + "...") if len(cur_t) > 68 else cur_t
                self.lbl_factory_task.configure(text=f"⚡ {short_t}" if short_t else "Очередь свободна")
            if not ap_alive:
                st_txt, st_fg = "⚪ ОСТАНОВЛЕН", "#94a3b8"
            elif paused:
                st_txt, st_fg = "⏸ ПАУЗА", "#f87171"
            elif cur_t:
                st_txt, st_fg = "⚡ РАБОТАЕТ", "#38bdf8"
            else:
                st_txt, st_fg = "🟢 ГОТОВ", "#4ade80"
            self.lbl_factory_state.configure(text=st_txt, fg=st_fg)
            self.btn_factory_toggle.configure(
                text="⏹ Стоп" if ap_alive else "▶ Запустить",
                bg="#dc2626" if ap_alive else "#16a34a",
            )
        if hasattr(self, "btn_proc") and self._is_factory_mode_project(self.current_project):
            self.btn_proc.configure(
                text="⏹ Стоп" if ap_alive else "🚀 Запустить",
                bg="#dc2626" if ap_alive else "#0d9488",
            )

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
        self._sync_add_task_btn_visibility()
        self.lbl_title.configure(text=f"📁 {proj} ({self.current_dept})")
        if hasattr(self, "scope_frame"):
            if proj == "ai_helper":
                if not self.scope_frame.winfo_ismapped():
                    self.scope_frame.pack(side=tk.LEFT, padx=(0, 8), before=self.status_btns["ALL"])
            else:
                self.scope_frame.pack_forget()
        if hasattr(self, "lbl_term_cwd"):
            self.lbl_term_cwd.configure(text=f"PS {proj}>")
        is_java = (self.current_dept == "Minecraft TwilightFox" and proj != "mc_server_launcher") or proj.startswith("Twilight")
        self.btn_build.configure(text="🔨 Собрать JAR" if is_java else "🗜 Собрать архив", bg="#d97706" if is_java else "#0284c7")
        if not self.btn_proc.winfo_ismapped():
            self.btn_proc.pack(side=tk.LEFT, padx=5, before=self.btn_build)
        if not self.btn_restart_proc.winfo_ismapped():
            self.btn_restart_proc.pack(side=tk.LEFT, padx=5, before=self.btn_build)

        if is_java:
            if hasattr(self, "btn_build_all_jars") and not self.btn_build_all_jars.winfo_ismapped():
                self.btn_build_all_jars.pack(side=tk.LEFT, padx=5, after=self.btn_build)
            if hasattr(self, "btn_jar_log") and not self.btn_jar_log.winfo_ismapped():
                self.btn_jar_log.pack(side=tk.LEFT, padx=5, after=self.btn_build_all_jars)
        else:
            if hasattr(self, "btn_build_all_jars"):
                self.btn_build_all_jars.pack_forget()
            if hasattr(self, "btn_jar_log"):
                self.btn_jar_log.pack_forget()

        if self._is_factory_mode_project(proj):
            ap_alive = self._is_autopilot_running()
            self.btn_proc.configure(text="⏹ Стоп" if ap_alive else "🚀 Запустить", bg="#dc2626" if ap_alive else "#0d9488")
        else:
            run = self._is_proj_running(proj)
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

    def _update_svc_btns(self) -> None:
        update_svc_btns_view(self, CORE_SERVICES)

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

        box.bind("<<Paste>>", lambda _e: (_paste(), "break")[1])

        def _save() -> None:
            import re
            raw_lines = [ln.strip() for ln in box.get("1.0", tk.END).splitlines() if ln.strip()]
            if raw_lines:
                seen, unique_tagged = set(), []
                for ln in raw_lines:
                    full = ln if ln.lower().startswith("проект:") else f"Проект: {self.current_project} | {ln}"
                    norm_key = re.sub(r"\s+", " ", full.lower())
                    if norm_key not in seen:
                        seen.add(norm_key)
                        unique_tagged.append(full)
                unified_dir = PROJECTS_ROOT / "ai_helper"
                unified_dir.mkdir(parents=True, exist_ok=True)
                tf = unified_dir / "tasks.txt"
                old = tf.read_text("utf-8") if tf.exists() else ""
                existing_keys = {re.sub(r"\s+", " ", l.strip().lower()) for l in old.splitlines() if l.strip()}
                to_add = [c for c in unique_tagged if re.sub(r"\s+", " ", c.lower()) not in existing_keys]
                if to_add:
                    tf.write_text(old + ("\n" if old and not old.endswith("\n") else "") + "\n".join(to_add) + "\n", encoding="utf-8")
                    for c in to_add:
                        m = re.match(r"^Проект\s*:\s*([A-Za-z0-9_.-]+)\s*\|", c, re.IGNORECASE)
                        target_p = m.group(1) if m else self.current_project
                        record_task_event(target_p, c, "В ОЧЕРЕДИ")
                    threading.Thread(target=sync_all_history, daemon=True).start()
                    threading.Thread(target=_wake_autopilot_after_add, daemon=True).start()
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

    def _start_proj_process(self, proj: str) -> None:
        on_line = lambda l: self.after(0, lambda x=l: self._log(x)) if self.current_project == proj else None
        on_exit = lambda rc: self.after(0, lambda: (self._log(f"⏹ [{proj}] завершён ({rc})."), self.select_project(self.current_project, force=True)))
        if self.current_dept == "Игровой отдел":
            self._log(f"🎮 Запуск Godot для {proj}...")
            proc = launch_godot_project(proj, on_line, on_exit)
            if proc:
                self.procs[proj] = proc
            return
        sp = PROJECTS_ROOT / proj / ENTRY_SCRIPTS.get(proj, "main.py")
        if not sp.exists():
            messagebox.showwarning("Нет скрипта", f"Не найден: {sp}")
            return
        self._log(f"🚀 Запуск {sp.name} (лог: {proj}/run.log)...")
        self.procs[proj] = spawn_logged_process(proj, sp, "run.log", on_line, on_exit)

    def toggle_proc(self) -> None:
        proj = self.current_project
        if self._is_factory_mode_project(proj):
            self.set_factory_running(not self._is_autopilot_running())
            self.select_project(proj, force=True)
            return
        if self._is_proj_running(proj):
            self._stop_proj_process(proj)
            self._log(f"⏹ [{proj}] остановлен.")
            self.select_project(proj, force=True)
            return
        self._start_proj_process(proj)
        self.select_project(proj, force=True)

    def restart_proc(self) -> None:
        proj = self.current_project
        if self._is_factory_mode_project(proj):
            self.restart_factory()
            return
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

    def run_factory_stress_test(self) -> None:
        stress_task = (
            "Проект: ai_helper | Стресс-тест 540+ строк: создай файл stress_test/big_module.py ровно на 540 строк "
            "(180 функций def func_001() -> int: ... def func_180() -> int:, по 3 строки на функцию), "
            "разбивая запись на порции по 60–75 строк через CREATE + === NEXT: дальше === и последующие APPEND"
        )
        unified_dir = PROJECTS_ROOT / "ai_helper"
        unified_dir.mkdir(parents=True, exist_ok=True)
        tf = unified_dir / "tasks.txt"
        old = tf.read_text("utf-8") if tf.exists() else ""
        tf.write_text(old + ("\n" if old and not old.endswith("\n") else "") + stress_task + "\n", encoding="utf-8")
        record_task_event("ai_helper", stress_task, "В ОЧЕРЕДИ")
        self.set_factory_running(True)
        self._log("🧪 Запущен стресс-тест фабрики на 540+ строк (stress_test/big_module.py)!")
        self.select_project("ai_helper", force=True)

    def restart_helper_app(self) -> None:
        self._log("🔄 Перезапуск AI Helper и всех фоновых служб...")
        threading.Thread(target=restart_ai_helper, daemon=True).start()

    def open_excel(self) -> None:
        from tracker_excel import export_tracker_excel
        sync_all_history()
        export_tracker_excel()
        if TRACKER_XLSX.exists():
            os.startfile(str(TRACKER_XLSX))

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

def _wake_autopilot_after_add() -> None:
    try:
        stop_flag = HELPER_DIR / "STOP.flag"
        if stop_flag.exists():
            stop_flag.unlink()
        import urllib.request
        req = urllib.request.Request(
            "http://127.0.0",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=1.5)
    except Exception:
        pass


if __name__ == "__main__":
    AIControlCenter().mainloop()

