import os
import re
import subprocess
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox

from i18n import t
from hub_runners import (
    HELPER_DIR,
    build_project_archive,
    build_twilight_jar,
    clear_stop_signal,
    launch_godot_project,
    stop_all_autopilot_instances,
    stop_external_process,
    wait_port_free,
)
=== END
<<< FIND
def stop_proj_process(app, proj: str) -> None:
    pr = app.procs.pop(proj, None)
    if pr and pr.poll() is None:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pr.pid)], capture_output=True)
    if proj in app.procs and app.procs[proj].poll() is None:
        try:
            app.procs[proj].terminate()
        except Exception:
            pass
    target_pattern = str(PROJECTS_ROOT / proj)
    stop_external_process(target_pattern)


def start_proj_process(app, proj: str) -> None:
    on_line = lambda l: app.after(0, lambda x=l: app._log(x)) if app.current_project == proj else None
    on_exit = lambda rc: app.after(0, lambda: (app._log(f"⏹ {t('proc.exited', '[{proj}] exited ({rc}).', proj=proj, rc=rc)}"), app.select_project(app.current_project, force=True)))
    if app.current_dept in ("Игровой отдел", "Game Dept"):
        app._log(f"🎮 {t('proc.godot_start', 'Starting Godot for {proj}...', proj=proj)}")
        proc = launch_godot_project(proj, on_line, on_exit)
        if proc:
            app.procs[proj] = proc
        return
    sp = PROJECTS_ROOT / proj / ENTRY_SCRIPTS.get(proj, "main.py")
    if not sp.exists():
        messagebox.showwarning(t("dlg.no_script_title", "Missing script"), t("dlg.no_script_msg", "Not found: {sp}", sp=sp))
        return
    app._log(f"🚀 {t('proc.starting', 'Starting {name} (log: {proj}/run.log)...', name=sp.name, proj=proj)}")
    from hub_runners import spawn_logged_process
    app.procs[proj] = spawn_logged_process(proj, sp, "run.log", on_line, on_exit)
=== REPLACE
def stop_proj_process(app, proj: str) -> None:
    pr = app.procs.pop(proj, None)
    if pr and pr.poll() is None:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pr.pid)], capture_output=True)
    if proj in app.procs and app.procs[proj].poll() is None:
        try:
            app.procs[proj].terminate()
        except Exception:
            pass
    if proj == "ai_helper":
        stop_all_autopilot_instances(8765)
        return
    target_pattern = str(PROJECTS_ROOT / proj)
    stop_external_process(target_pattern)


def start_proj_process(app, proj: str) -> None:
    on_line = lambda l: app.after(0, lambda x=l: app._log(x)) if app.current_project == proj else None
    on_exit = lambda rc: app.after(0, lambda: (app._log(f"⏹ {t('proc.exited', '[{proj}] exited ({rc}).', proj=proj, rc=rc)}"), app.select_project(app.current_project, force=True)))
    if proj == "ai_helper":
        clear_stop_signal()
        stop_all_autopilot_instances(8765)
        if not wait_port_free(8765, timeout_sec=4.0):
            app._log("⚠️ Порт 8765 всё ещё занят — повторная принудительная очистка...")
            stop_all_autopilot_instances(8765)
            wait_port_free(8765, timeout_sec=2.0)
    if app.current_dept in ("Игровой отдел", "Game Dept"):
        app._log(f"🎮 {t('proc.godot_start', 'Starting Godot for {proj}...', proj=proj)}")
        proc = launch_godot_project(proj, on_line, on_exit)
        if proc:
            app.procs[proj] = proc
        return
    sp = PROJECTS_ROOT / proj / ENTRY_SCRIPTS.get(proj, "main.py")
    if not sp.exists():
        messagebox.showwarning(t("dlg.no_script_title", "Missing script"), t("dlg.no_script_msg", "Not found: {sp}", sp=sp))
        return
    app._log(f"🚀 {t('proc.starting', 'Starting {name} (log: {proj}/run.log)...', name=sp.name, proj=proj)}")
    from hub_runners import spawn_logged_process
    app.procs[proj] = spawn_logged_process(proj, sp, "run.log", on_line, on_exit)
from tracker_excel import (
    DEPARTMENTS,
    PROJECTS_ROOT,
    TRACKER_XLSX,
    delete_task_record,
    export_tracker_excel,
    record_task_event,
    reset_task_record,
    sync_all_history,
)

ENTRY_SCRIPTS = {
    "ai_helper": "core/autopilot.py",
    "builders_parser": "main.py",
    "Hunterjob": "app.py",
    "mc_server_launcher": "launcher_ui.py",
    "my_bot": "main.py",
    "wb_stocks_service": "main.py",
    "сайт": "main.py",
    "verblume-v2": "main.py",
}


def wake_autopilot_after_add() -> None:
    try:
        stop_flag = HELPER_DIR / "STOP.flag"
        if stop_flag.exists():
            stop_flag.unlink()
        import urllib.request
        url = "http://127.0.0.1" + ":8765/api/resume"
        req = urllib.request.Request(
            url,
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=1.5)
    except Exception:
        pass


def open_add_task_dialog(app) -> None:
    app.update_idletasks()
    dlg = tk.Toplevel(app)
    dlg.title(t("dlg.add_tasks_title", "New tasks -> {proj}", proj=app.current_project))
    w, h = 540, 290
    x = app.winfo_rootx() + (app.winfo_width() - w) // 2
    y = app.winfo_rooty() + (app.winfo_height() - h) // 2
    dlg.geometry(f"{w}x{h}+{max(0, x)}+{max(0, y)}")
    dlg.configure(bg="#0f172a")
    dlg.transient(app)
    dlg.grab_set()

    tk.Label(
        dlg,
        text=t("dlg.add_tasks_hint", "Enter task for {proj} (each line is a separate task):", proj=app.current_project),
        bg="#0f172a",
        fg="#38bdf8",
        font=("Segoe UI", 10, "bold"),
    ).pack(anchor=tk.W, padx=12, pady=(10, 6))
    box = tk.Text(
        dlg,
        bg="#1e293b",
        fg="#f8fafc",
        insertbackground="#38bdf8",
        font=("Segoe UI", 10),
        relief=tk.FLAT,
        height=8,
        wrap=tk.WORD,
    )
    box.pack(fill=tk.BOTH, expand=True, padx=12)
    box.focus_set()

    def _paste() -> None:
        try:
            box.insert(tk.INSERT, app.clipboard_get())
        except Exception:
            pass

    box.bind("<<Paste>>", lambda _e: (_paste(), "break")[1])

    def _save() -> None:
        raw_lines = [ln.strip() for ln in box.get("1.0", tk.END).splitlines() if ln.strip()]
        if raw_lines:
            seen, unique_tagged = set(), []
            for ln in raw_lines:
                full = ln if ln.lower().startswith("проект:") else f"Проект: {app.current_project} | {ln}"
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
                    target_p = m.group(1) if m else app.current_project
                    record_task_event(target_p, c, "В ОЧЕРЕДИ")
                threading.Thread(target=sync_all_history, daemon=True).start()
                threading.Thread(target=wake_autopilot_after_add, daemon=True).start()
                app.select_project(app.current_project, force=True)
        dlg.destroy()

    bar = tk.Frame(dlg, bg="#0f172a")
    bar.pack(fill=tk.X, padx=12, pady=10)
    tk.Button(bar, text=f"📋 {t('dlg.paste_clipboard', 'Paste from clipboard')}", bg="#334155", fg="#fff", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=10, pady=5, cursor="hand2", command=_paste).pack(side=tk.LEFT)
    tk.Button(bar, text=f"✅ {t('dlg.add_to_queue', 'Add to queue')}", bg="#16a34a", fg="#fff", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=12, pady=5, cursor="hand2", command=_save).pack(side=tk.RIGHT)

def is_proj_running(app, proj: str) -> bool:
    p = app.procs.get(proj)
    if p is not None and p.poll() is None: return True
    app.procs.pop(proj, None)
    return False


def stop_proj_process(app, proj: str) -> None:
    pr = app.procs.pop(proj, None)
    if pr and pr.poll() is None:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pr.pid)], capture_output=True)
    if proj in app.procs and app.procs[proj].poll() is None:
        try:
            app.procs[proj].terminate()
        except Exception:
            pass
    target_pattern = str(PROJECTS_ROOT / proj)
    stop_external_process(target_pattern)


def start_proj_process(app, proj: str) -> None:
    on_line = lambda l: app.after(0, lambda x=l: app._log(x)) if app.current_project == proj else None
    on_exit = lambda rc: app.after(0, lambda: (app._log(f"⏹ {t('proc.exited', '[{proj}] exited ({rc}).', proj=proj, rc=rc)}"), app.select_project(app.current_project, force=True)))
    if app.current_dept in ("Игровой отдел", "Game Dept"):
        app._log(f"🎮 {t('proc.godot_start', 'Starting Godot for {proj}...', proj=proj)}")
        proc = launch_godot_project(proj, on_line, on_exit)
        if proc:
            app.procs[proj] = proc
        return
    sp = PROJECTS_ROOT / proj / ENTRY_SCRIPTS.get(proj, "main.py")
    if not sp.exists():
        messagebox.showwarning(t("dlg.no_script_title", "Missing script"), t("dlg.no_script_msg", "Not found: {sp}", sp=sp))
        return
    app._log(f"🚀 {t('proc.starting', 'Starting {name} (log: {proj}/run.log)...', name=sp.name, proj=proj)}")
    from hub_runners import spawn_logged_process
    app.procs[proj] = spawn_logged_process(proj, sp, "run.log", on_line, on_exit)


def build_all_twilight_jars_action(app) -> None:
    builder = HELPER_DIR / "jar_builder.py"
    if not builder.exists():
        app._log(f"❌ {t('jar.builder_missing', 'File jar_builder.py not found.')}")
        return
    plugins = list(DEPARTMENTS.get("Minecraft TwilightFox", []))

    def _run_all() -> None:
        batch_id = f"JAR-{datetime.now().strftime('%H%M%S')}"
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        fin_stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        app.after(0, lambda: app._log(f"\n🚀 {t('jar.batch_start', '[{batch_id}] Batch building {count} TwilightFox plugins...', batch_id=batch_id, count=len(plugins))}"))
        ok_list, err_list = [], []
        for idx, p in enumerate(plugins, 1):
            p_dir = PROJECTS_ROOT / p
            if not p_dir.exists():
                continue
            item_id = f"{batch_id}-{idx:02d}"
            app.after(0, lambda name=p, bid=item_id: app._log(f"🔨 {t('jar.building_item', '[{bid}] Building {name}...', bid=bid, name=name)}"))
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
                record_task_event(p, f"[{item_id}] Build JAR ({p})", "ГОТОВО", finished_at=fin_stamp)
            else:
                err_list.append(p)
                record_task_event(p, f"[{item_id}] Build JAR ({p})", "ОШИБКА", finished_at=fin_stamp, error_log=out[-2500:])
                app.after(0, lambda name=p, bid=item_id, msg=out[-500:]: app._log(f"❌ {t('jar.item_error', '[{bid}] Error in {name}:', bid=bid, name=name)}\n{msg}"))
        sync_all_history()
        summary = f"\n📊 {t('jar.batch_summary', '[{batch_id}] JAR build summary: ✅ Success: {ok} | ❌ Failed: {err}', batch_id=batch_id, ok=len(ok_list), err=len(err_list))}"
        if err_list:
            summary += f" ({', '.join(err_list)})"
        app.after(0, lambda: (app._log(summary), app.select_project(app.current_project, force=True)))

    threading.Thread(target=_run_all, daemon=True).start()


def run_stress_test_action(app) -> None:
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
    app.set_factory_running(True)
    app._log(f"🧪 {t('stress.started', 'Started 540+ line factory stress test (stress_test/big_module.py)!')}")
    app.select_project("ai_helper", force=True)


def open_excel_action() -> None:
    sync_all_history()
    export_tracker_excel()
    if TRACKER_XLSX.exists():
        os.startfile(str(TRACKER_XLSX))
