import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk
from git_export import git_push_all_projects, git_push_repo
from tracker_excel import DEPARTMENTS, PROJECTS_ROOT, TRACKER_XLSX, get_project_records, record_task_event, sync_all_history

HELPER_DIR = Path(__file__).resolve().parent
ACTIVE_FILE = HELPER_DIR / "active_project.txt"
STRICT_LOCK_FILE = HELPER_DIR / "strict_project.lock"
ENTRY_SCRIPTS = {"ai_helper": "autopilot.py", "builders_parser": "main.py", "Hunterjob": "app.py", "my_bot": "main.py", "wb_stocks_service": "main.py", "сайт": "main.py"}
CORE_SERVICES = {"autopilot": ("Автопилот", "autopilot.py"), "watcher": ("Наблюдатель", "task_watcher.py"), "bridge": ("Мобильный мост", "remote_bridge.py")}

def _get_windows_desktop() -> Path:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            val, _ = winreg.QueryValueEx(key, "Desktop")
            return Path(os.path.expandvars(val))
    except Exception:
        return Path(os.path.expanduser("~")) / "Desktop"

def create_desktop_shortcut() -> None:
    try:
        desktop = _get_windows_desktop()
        if not desktop.exists():
            return
        lnk = desktop / "AI Control Center.lnk"
        pyw = Path(sys.executable).with_name("pythonw.exe")
        tgt = str(pyw if pyw.exists() else sys.executable)
        scr = str(Path(__file__).resolve())
        cmd = f'$ws=New-Object -ComObject WScript.Shell;$s=$ws.CreateShortcut("{lnk}");$s.TargetPath="{tgt}";$s.Arguments=\'"{scr}"\';$s.WorkingDirectory="{HELPER_DIR}";$s.Save()'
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
        self.current_dept = list(DEPARTMENTS.keys())[0]
        self.current_project = DEPARTMENTS[self.current_dept][0]
        self._last_snapshot = None
        s = ttk.Style(self)
        s.theme_use("clam")
        for k, bg, fg, f in [
            ("TFrame", "#0f172a", None, None),
            ("Card.TFrame", "#1e293b", None, None),
            ("TLabel", "#0f172a", "#f8fafc", ("Segoe UI", 10)),
            ("Header.TLabel", "#0f172a", "#38bdf8", ("Segoe UI", 14, "bold")),
            ("Sub.TLabel", "#1e293b", "#94a3b8", ("Segoe UI", 9)),
            ("Treeview", "#1e293b", "#f1f5f9", ("Segoe UI", 9)),
            ("Treeview.Heading", "#334155", "#f8fafc", ("Segoe UI", 9, "bold")),
        ]:
            kw = {"background": bg}
            if fg:
                kw["foreground"] = fg
            if f:
                kw["font"] = f
            if k == "Treeview":
                kw["fieldbackground"] = bg
                kw["rowheight"] = 26
            s.configure(k, **kw)
        s.map("Treeview", background=[("selected", "#2563eb")])
        self._build_ui()
        create_desktop_shortcut()
        self.refresh_all()
        self.after(3000, self._auto_tick)

    def _btn(self, p, t: str, bg: str, cmd) -> tk.Button:
        return tk.Button(p, text=t, bg=bg, fg="#fff", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=10, pady=5, cursor="hand2", command=cmd)

def _build_ui(self) -> None:
        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)
        ttk.Label(top, text="AI CONTROL CENTER", style="Header.TLabel").pack(side=tk.LEFT)
        bar = ttk.Frame(top)
        bar.pack(side=tk.RIGHT)
        self.svc_btns: dict[str, tk.Button] = {}
        for key, (label, _scr) in CORE_SERVICES.items():
            b = self._btn(bar, f"● {label}", "#334155", lambda k=key: self.toggle_core_service(k))
            b.pack(side=tk.LEFT, padx=3)
            self.svc_btns[key] = b
        self._btn(bar, "🚀 Запушить ВСЁ", "#7c3aed", self.push_all_git).pack(side=tk.LEFT, padx=4)
        self._btn(bar, "📊 Excel-трекер", "#0284c7", self.open_excel).pack(side=tk.LEFT, padx=4)

        dbar = ttk.Frame(self, padding=(10, 0, 10, 8))
        dbar.pack(fill=tk.X)
        self.dept_btns = {
            d: tk.Button(dbar, text=d, font=("Segoe UI", 10, "bold"), bg="#1e293b", fg="#e2e8f0", relief=tk.FLAT, padx=14, pady=6, cursor="hand2", command=lambda x=d: self.select_department(x))
            for d in DEPARTMENTS
        }
        for b in self.dept_btns.values():
            b.pack(side=tk.LEFT, padx=4)

        body = ttk.Frame(self, padding=(10, 4, 10, 10))
        body.pack(fill=tk.BOTH, expand=True)
        left = ttk.Frame(body, width=250, style="Card.TFrame", padding=8)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        left.pack_propagate(False)
        ttk.Label(left, text="Проекты / Плагины", background="#1e293b", foreground="#38bdf8", font=("Segoe UI", 10, "bold")).pack(anchor=tk.W, pady=(0, 6))
        self.proj_list = tk.Listbox(left, bg="#0f172a", fg="#f8fafc", selectbackground="#2563eb", font=("Segoe UI", 10), relief=tk.FLAT, highlightthickness=0)
        self.proj_list.pack(fill=tk.BOTH, expand=True)
        self.proj_list.bind("<<ListboxSelect>>", lambda _e: self.select_project(self.proj_list.get(self.proj_list.curselection()[0])) if self.proj_list.curselection() else None)

        right = ttk.Frame(body)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ctrl = ttk.Frame(right, style="Card.TFrame", padding=10)
        ctrl.pack(fill=tk.X, pady=(0, 8))
        self.lbl_title = ttk.Label(ctrl, text="", background="#1e293b", foreground="#fff", font=("Segoe UI", 12, "bold"))
        self.lbl_title.pack(anchor=tk.W)
        self.lbl_stat = ttk.Label(ctrl, text="", style="Sub.TLabel")
        self.lbl_stat.pack(anchor=tk.W, pady=(2, 8))

        act = ttk.Frame(ctrl, style="Card.TFrame")
        act.pack(fill=tk.X)
        self._btn(act, "🔒 Работать строго здесь", "#16a34a", self.start_strict).pack(side=tk.LEFT, padx=(0, 5))
        self._btn(act, "➕ Задача", "#2563eb", self.add_task).pack(side=tk.LEFT, padx=5)
        self._btn(act, "📦 Commit & Push проект", "#6d28d9", self.push_current_git).pack(side=tk.LEFT, padx=5)
        self.btn_proc = self._btn(act, "Запустить", "#0d9488", self.toggle_proc)
        self.btn_proc.pack(side=tk.LEFT, padx=5)
        self.btn_jar = self._btn(act, "🔨 Собрать JAR", "#d97706", self.build_jar)
        self.btn_jar.pack(side=tk.LEFT, padx=5)
        self._btn(act, "📂 Папка", "#475569", lambda: os.startfile(str(PROJECTS_ROOT / self.current_project)) if (PROJECTS_ROOT / self.current_project).exists() else None).pack(side=tk.LEFT, padx=5)

        paned = tk.PanedWindow(right, orient=tk.VERTICAL, bg="#0f172a", sashwidth=5)
        paned.pack(fill=tk.BOTH, expand=True)
        hf = ttk.Frame(paned)
        paned.add(hf, height=350)

        self.tree = ttk.Treeview(hf, columns=("id", "status", "task", "fin", "err"), show="headings")
        for c, t, w in [("id", "ID", 45), ("status", "Статус", 100), ("task", "Задача", 440), ("fin", "Время", 125), ("err", "Ошибка / Лог", 230)]:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor=tk.CENTER if c in ("id", "status", "fin") else tk.W)
        for tag, bg, fg in [("ГОТОВО", "#14532d", "#dcfce7"), ("ОШИБКА", "#7f1d1d", "#fee2e2"), ("В ОЧЕРЕДИ", "#1e293b", "#fde047")]:
            self.tree.tag_configure(tag, background=bg, foreground=fg)
        sb = ttk.Scrollbar(hf, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.bind("<<TreeviewSelect>>", self._on_row_sel)

        lf = ttk.Frame(paned, style="Card.TFrame", padding=6)
        paned.add(lf, height=180)
        ttk.Label(lf, text="Детальный лог, статус Git и ошибка выбранной задачи:", style="Sub.TLabel").pack(anchor=tk.W)
        self.log_box = tk.Text(lf, bg="#020617", fg="#e2e8f0", font=("Consolas", 9), relief=tk.FLAT, height=8)
        self.log_box.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

def _update_service_buttons(self) -> None:
        for key, (label, _scr) in CORE_SERVICES.items():
            alive = key in self.svc_procs and self.svc_procs[key].poll() is None
            self.svc_btns[key].configure(
                text=f"🟢 {label}" if alive else f"⚪ {label}",
                bg="#15803d" if alive else "#334155",
            )

    def toggle_core_service(self, key: str) -> None:
        label, scr = CORE_SERVICES[key]
        if key in self.svc_procs and self.svc_procs[key].poll() is None:
            self.svc_procs[key].terminate()
            self._append_log(f"⏹ Служба [{label}] остановлена.")
        else:
            sp = HELPER_DIR / scr
            if not sp.exists():
                messagebox.showwarning("Не найдено", f"Скрипт не найден: {sp}")
                return
            self.svc_procs[key] = subprocess.Popen([sys.executable, str(sp)], cwd=str(HELPER_DIR))
            self._append_log(f"🚀 Служба [{label}] запущена в фоне без браузера.")
        self._update_service_buttons()

    def push_current_git(self) -> None:
        proj = self.current_project
        p_dir = PROJECTS_ROOT / proj
        def _run():
            self.after(0, lambda: self._append_log(f"📦 Commit & Push для [{proj}]..."))
            res = git_push_repo(p_dir)
            self.after(0, lambda: self._append_log(res))
        threading.Thread(target=_run, daemon=True).start()

    def push_all_git(self) -> None:
        def _run():
            self.after(0, lambda: self._append_log("🚀 Запуск массового Commit & Push по всем отделам..."))
            res = git_push_all_projects(PROJECTS_ROOT)
            self.after(0, lambda: self._append_log(res))
        threading.Thread(target=_run, daemon=True).start()

    def _append_log(self, msg: str) -> None:
        self.log_box.insert(tk.END, f"\n{msg}\n")
        self.log_box.see(tk.END)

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

    def select_project(self, proj: str, force: bool = False) -> None:
        self.current_project = proj
        self.lbl_title.configure(text=f"📁 {proj} ({self.current_dept})")
        self.btn_jar.configure(state=tk.NORMAL if proj.startswith("Twilight") else tk.DISABLED)
        run = proj in self.procs and self.procs[proj].poll() is None
        self.btn_proc.configure(text="⏹ Стоп" if run else "🚀 Запустить", bg="#dc2626" if run else "#0d9488")
        recs = get_project_records(proj)
        snap = (proj, tuple((r[0], r[1], r[4], r[6]) for r in recs))
        if not force and snap == self._last_snapshot:
            return
        self._last_snapshot = snap
        self.lbl_stat.configure(text=f"✅ Готово: {sum(r[1]=='ГОТОВО' for r in recs)} | ⏳ В очереди: {sum(r[1]=='В ОЧЕРЕДИ' for r in recs)} | ❌ Ошибок: {sum(r[1]=='ОШИБКА' for r in recs)}")
        sel_tid = None
        sel = self.tree.selection()
        if sel:
            sel_tid = str(self.tree.item(sel[0], "values")[0])
        self.tree.delete(*self.tree.get_children())
        target_iid = None
        for r in recs:
            iid = self.tree.insert("", tk.END, values=(r[0], r[1], r[2], r[4], r[6]), tags=(r[1],))
            if sel_tid and str(r[0]) == sel_tid:
                target_iid = iid
        if target_iid:
            self.tree.selection_set(target_iid)
        elif recs and force:
            self._show_rec(recs[0])

    def _on_row_sel(self, _e=None) -> None:
        sel = self.tree.selection()
        if sel:
            tid = str(self.tree.item(sel[0], "values")[0])
            for r in get_project_records(self.current_project):
                if str(r[0]) == tid:
                    self._show_rec(r)
                    break

    def _show_rec(self, r: tuple) -> None:
        self.log_box.delete("1.0", tk.END)
        self.log_box.insert("1.0", f"ID #{r[0]} | {r[1]} | Старт: {r[3] or '-'} | Финиш: {r[4] or '-'}\nЗадача: {r[2]}\nФайлы: {r[5] or '-'}\n{'-'*65}\nЛог / Ошибка:\n{r[6] or 'Ошибок нет.'}")

    def start_strict(self) -> None:
        p = PROJECTS_ROOT / self.current_project
        p.mkdir(parents=True, exist_ok=True)
        ACTIVE_FILE.write_text(str(p), encoding="utf-8")
        STRICT_LOCK_FILE.write_text(self.current_project, encoding="utf-8")
        self._append_log(f"🔒 Строгий режим: автопилот зафиксирован в {self.current_project}.")

    def add_task(self) -> None:
        txt = simpledialog.askstring("Новая задача", f"Задача для {self.current_project}:", parent=self)
        if txt and txt.strip():
            c = txt.strip()
            p = PROJECTS_ROOT / self.current_project
            p.mkdir(parents=True, exist_ok=True)
            tf = p / "tasks.txt"
            old = tf.read_text("utf-8") if tf.exists() else ""
            tf.write_text(old + ("\n" if old and not old.endswith("\n") else "") + c + "\n", encoding="utf-8")
            record_task_event(self.current_project, c, "В ОЧЕРЕДИ")
            sync_all_history()
            self.select_project(self.current_project, force=True)

    def toggle_proc(self) -> None:
        proj = self.current_project
        if proj in self.procs and self.procs[proj].poll() is None:
            self.procs[proj].terminate()
            self.select_project(proj, force=True)
            return
        sp = PROJECTS_ROOT / proj / ENTRY_SCRIPTS.get(proj, "main.py")
        if not sp.exists():
            messagebox.showwarning("Нет скрипта", f"Не найден: {sp}")
            return
        self.procs[proj] = subprocess.Popen([sys.executable, str(sp)], cwd=str(sp.parent))
        self.select_project(proj, force=True)

    def build_jar(self) -> None:
        proj = self.current_project
        b = HELPER_DIR / "jar_builder.py"
        if not b.exists():
            return
        def _run():
            self.after(0, lambda: self._append_log(f"🔨 Сборка JAR для {proj}..."))
            res = subprocess.run([sys.executable, str(b), proj], cwd=str(HELPER_DIR), capture_output=True, text=True)
            out = (res.stdout or "") + "\n" + (res.stderr or "")
            record_task_event(proj, f"Сборка JAR ({proj})", "ГОТОВО" if res.returncode == 0 else "ОШИБКА", error_log="" if res.returncode == 0 else out[-500:])
            sync_all_history()
            self.after(0, lambda: self.select_project(proj, force=True))
        threading.Thread(target=_run, daemon=True).start()

    def open_excel(self) -> None:
        sync_all_history()
        if TRACKER_XLSX.exists():
            os.startfile(str(TRACKER_XLSX))

    def refresh_all(self) -> None:
        sync_all_history()
        self._update_service_buttons()
        self.select_department(self.current_dept)

    def _auto_tick(self) -> None:
        try:
            sync_all_history()
            self._update_service_buttons()
            self.select_project(self.current_project, force=False)
        except Exception:
            pass
        self.after(3000, self._auto_tick)

if __name__ == "__main__":
    AIControlCenter().mainloop()
