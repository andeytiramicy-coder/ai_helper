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
    launch_godot_project,
    stop_external_process,
)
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
        for flag_name in ("STOP.flag", "PAUSE.flag", "pause.flag"):
            flag_path = HELPER_DIR / flag_name
            if flag_path.exists():
                flag_path.unlink()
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


def retry_task_from_ui(app, project: str, task_text: str) -> None:
    reset_task_record(project, task_text)
    wake_autopilot_after_add()
    threading.Thread(target=sync_all_history, daemon=True).start()
    if app is not None and hasattr(app, "select_project"):
        app.select_project(project, force=True)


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
            tagged_lines = [
                ln if ln.lower().startswith("проект:") else f"Проект: {app.current_project} | {ln}"
                for ln in raw_lines
            ]
            unified_dir = PROJECTS_ROOT / "ai_helper"
            unified_dir.mkdir(parents=True, exist_ok=True)
            tf = unified_dir / "tasks.txt"
            old = tf.read_text("utf-8") if tf.exists() else ""
            tf.write_text(old + ("\n" if old and not old.endswith("\n") else "") + "\n".join(tagged_lines) + "\n", encoding="utf-8")
            for c in tagged_lines:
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


def _collect_token_report(usage_file: Path) -> tuple[str, str]:
    import json
    import time

    now_ts = time.time()
    win_1h = win_3h = total_b = think_t = read_t = patch_t = err_t = 0
    summaries: list[dict] = []
    alerts: list[str] = []
    if usage_file.exists():
        for raw in usage_file.read_text("utf-8", errors="replace").splitlines():
            if not raw.strip():
                continue
            try:
                rec = json.loads(raw)
            except Exception:
                continue
            if rec.get("event") == "TASK_SUMMARY":
                summaries.append(rec)
                continue
            sb = int(rec.get("step_burned") or 0)
            ep = float(rec.get("epoch") or 0)
            total_b += sb
            win_1h += sb if ep >= now_ts - 3600 else 0
            win_3h += sb if ep >= now_ts - 10800 else 0
            think_t += int(rec.get("thinking_tokens") or 0)
            cat = str(rec.get("category") or "OTHER")
            direct = int(rec.get("input_tokens") or 0) + int(rec.get("thinking_tokens") or 0) + int(rec.get("output_tokens") or 0)
            if cat == "FILE_READ":
                read_t += direct
            elif cat == "PATCH_CODE":
                patch_t += direct
            elif cat == "ERRORS":
                err_t += direct
            for al in rec.get("alerts") or []:
                alerts.append(f"[{rec.get('ts', '')}] {rec.get('project', '')}: {al}")
    summaries.sort(key=lambda x: int(x.get("total_burned") or 0), reverse=True)
    hdr_txt = (
        f"⏱ 1ч: {win_1h:,} tok | 3ч: {win_3h:,} tok | Всего: {total_b:,} tok\n"
        f"🧠 Мысли: ~{think_t:,} | 📖 Чтение: {read_t:,} | 🩹 Код: {patch_t:,} | ⚠️ Ошибки: {err_t:,}"
    )
    body = ["=== 🔥 ТОП САМЫХ ДОРОГИХ ЗАДАЧ ==="]
    for i, s in enumerate(summaries[:10], 1):
        body.append(
            f"  {i}. [{s.get('project', '?')}] {int(s.get('total_burned', 0)):,} tok "
            f"(Мысли ~{int(s.get('thinking_tokens', 0)):,}, READ: {s.get('read_count', 0)}, Пик: {s.get('top_sink', 'OTHER')}) — {s.get('task', '')}"
        )
    if not summaries:
        body.append("  (Пока нет завершённых задач в token_usage.jsonl)")
    body.append("\n=== 🚨 ПОСЛЕДНИЕ АЛЕРТЫ ПРОСАДОК ===")
    body.extend([f"  • {a}" for a in alerts[-12:][::-1]] or ["  (Просадок пока нет)"])
    return hdr_txt, "\n".join(body)


def open_token_stats_dialog(app) -> None:
    usage_file = HELPER_DIR / "token_usage.jsonl"
    hdr_txt, body_txt = _collect_token_report(usage_file)
    app.update_idletasks()
    dlg = tk.Toplevel(app)
    dlg.title("📊 Статистика токенов (token_usage.jsonl)")
    w, h = 720, 460
    x = app.winfo_rootx() + max(0, (app.winfo_width() - w) // 2)
    y = app.winfo_rooty() + max(0, (app.winfo_height() - h) // 2)
    dlg.geometry(f"{w}x{h}+{x}+{y}")
    dlg.configure(bg="#0f172a")
    dlg.transient(app)
    tk.Label(dlg, text=hdr_txt, bg="#1e293b", fg="#38bdf8", font=("Segoe UI", 9, "bold"), justify=tk.LEFT, padx=10, pady=8).pack(fill=tk.X, padx=10, pady=(10, 6))
    txt = tk.Text(dlg, bg="#020617", fg="#e2e8f0", font=("Consolas", 9), relief=tk.FLAT, wrap=tk.WORD, padx=10, pady=8)
    txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 8))
    txt.insert("1.0", body_txt)
    txt.configure(state=tk.DISABLED)
    def _copy_report() -> None:
        from token_tracker import build_token_report_text
        report = build_token_report_text(usage_file)
        dlg.clipboard_clear()
        dlg.clipboard_append(report)
        dlg.update()
        btn_copy.configure(text="✅ Скопировано!", bg="#15803d")
        dlg.after(1500, lambda: btn_copy.winfo_exists() and btn_copy.configure(text="📋 Копировать отчёт", bg="#0284c7"))

    bar = tk.Frame(dlg, bg="#0f172a")
    bar.pack(fill=tk.X, padx=10, pady=(0, 10))
    tk.Button(bar, text="🗑 Очистить", bg="#991b1b", fg="#fff", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=10, pady=4, command=lambda: (usage_file.write_text("", encoding="utf-8") if usage_file.exists() else None, dlg.destroy(), open_token_stats_dialog(app))).pack(side=tk.LEFT)
    btn_copy = tk.Button(bar, text="📋 Копировать отчёт", bg="#0284c7", fg="#fff", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=12, pady=4, cursor="hand2", command=_copy_report)
    btn_copy.pack(side=tk.LEFT, padx=(8, 0))
    tk.Button(bar, text="Закрыть", bg="#334155", fg="#fff", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=12, pady=4, command=dlg.destroy).pack(side=tk.RIGHT)
