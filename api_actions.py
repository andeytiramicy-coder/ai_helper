import os
import re
import subprocess
import traceback
from engine import (
    ACTIVE_FILE,
    PROJECTS_ROOT,
    STATE,
    get_project_dir,
    handle_step,
    log,
)
from file_ops import export_context_doc
from git_export import git_push_all_projects, git_push_repo
from remote_bridge import DEVICE_FILE, is_local_req
from remote_screen import handle_input


def dispatch_post(path: str, data: dict, handler) -> dict:
    proj = get_project_dir()

    if path == "/api/input":
        handle_input(data)
        return {"ok": True}
    if path == "/api/pause":
        STATE["paused"] = True
        log("⏸ Пауза")
        return {"ok": True}
    if path == "/api/resume":
        STATE["paused"] = False
        log("▶️ Запуск")
        return {"ok": True}
    if path == "/api/reset_task":
        STATE["current_task"], STATE["retries"] = None, 0
        log("🔄 Сброс шага")
        return {"ok": True}
    if path == "/api/restart":
        log("🔄 Рестарт ядра...")
        import sys, threading, time
        from pathlib import Path
        def _do_restart():
            time.sleep(0.25)
            bat = Path(__file__).parent / "run_factory.bat"
            no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            if bat.exists():
                subprocess.Popen(["cmd.exe", "/c", str(bat)], cwd=str(bat.parent), creationflags=no_win)
            else:
                subprocess.Popen([sys.executable, str(Path(__file__).parent / "autopilot.py")], cwd=str(Path(__file__).parent), creationflags=no_win)
            os._exit(42)
        threading.Thread(target=_do_restart, daemon=True).start()
        return {"ok": True}
    if path == "/api/reset_device" and is_local_req(handler):
        if DEVICE_FILE.exists():
            DEVICE_FILE.unlink()
        log("🔓 Привязка телефона сброшена!")
        return {"ok": True}
    if path == "/api/switch_proj":
        ACTIVE_FILE.write_text(str(PROJECTS_ROOT / data["name"]), encoding="utf-8")
        get_project_dir()
        log(f"📂 Проект: {data['name']}")
        return {"ok": True}
    if path == "/api/create_proj":
        n = re.sub(r"[^a-zA-Z0-9_-]", "_", data["name"])
        ACTIVE_FILE.write_text(str(PROJECTS_ROOT / n), encoding="utf-8")
        get_project_dir()
        log(f"🆕 Проект: {n}")
        return {"ok": True}
    if path == "/api/save_tasks":
        (proj / "tasks.txt").write_text(data.get("tasks", "").strip() + "\n", encoding="utf-8")
        log("💾 Очередь сохранена")
        return {"ok": True}
    if path == "/api/git_push":
        log(git_push_repo(proj, data.get("remote", "")))
        return {"ok": True}
    if path == "/api/git_push_all":
        log(git_push_all_projects(PROJECTS_ROOT))
        return {"ok": True}
    if path == "/api/ask_manager":
        STATE["manager_req"] = data["text"]
        log("💬 Задача передана ИИ-Менеджеру")
        return {"ok": True}
    if path == "/api/improve_file":
        f_rel, note = data["file"], data["note"]
        tf = proj / "tasks.txt"
        tf.write_text(
            f"Сначала прочитай {f_rel} через READ, затем полностью очисти и перепиши его ({note}) через REPLACE_ALL\n"
            + (tf.read_text("utf-8") if tf.exists() else ""),
            encoding="utf-8",
        )
        log(f"♻️ Оптимизация: {f_rel}")
        return {"ok": True}
    if path == "/api/read_file":
        f = (proj / data["file"]).resolve()
        return {"content": f.read_text("utf-8") if f.is_relative_to(proj.resolve()) and f.exists() else ""}
    if path == "/api/write_file":
        f = (proj / data["file"]).resolve()
        if f.is_relative_to(proj.resolve()):
            f.write_text(data["content"], encoding="utf-8")
            export_context_doc(proj)
            log(f"✏️ Вручную сохранен: {data['file']}")
        return {"ok": True}
    if path == "/api/git_undo":
        subprocess.run(["git", "reset", "--hard", "HEAD~1"], cwd=proj, capture_output=True)
        export_context_doc(proj)
        log("↩️ Откат Git")
        return {"ok": True}

    try:
        return handle_step(data)
    except Exception:
        log(f"💥 ОШИБКА:\n{traceback.format_exc()}")
        return {"action": "wait"}
