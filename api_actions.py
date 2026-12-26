import os
import re
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path
from detailed_logger import log_error, log_http, log_step
from engine import (
    ACTIVE_FILE,
    PROCESSED,
    PROJECTS_ROOT,
    STATE,
    get_project_dir,
    handle_step,
    log,
    normalize_task_key,
)
from file_ops import export_context_doc
from git_export import git_push_all_projects, git_push_repo
from remote_bridge import DEVICE_FILE, is_local_req
from remote_screen import handle_input
from task_queue import mark_task_in_files

STOP_FLAG = Path(__file__).parent / "STOP.flag"


def _clear_stop_and_wake(proj: Path) -> None:
    if STOP_FLAG.exists():
        try:
            STOP_FLAG.unlink()
        except Exception:
            pass
    STATE["manual_stop"] = False
    STATE["idle_paused"] = False
    STATE["paused"] = False


def dispatch_post(path: str, data: dict, handler) -> dict:
    proj = get_project_dir()
    client_ip = getattr(handler, "client_address", ("?", 0))[0] if handler else "?"
    if path not in ("/api/input", "/api/read_file"):
        safe_keys = {k: (str(v)[:140] if not isinstance(v, (dict, list)) else f"len={len(v)}") for k, v in (data or {}).items()}
        log_http(f"POST {path} от {client_ip}", project=proj.name, snippet=f"payload={safe_keys}" if safe_keys else "", also_print=False)

    if path == "/api/input":
        handle_input(data)
        return {"ok": True}
    if path == "/api/pause":
        STATE["manual_stop"] = True
        STATE["idle_paused"] = False
        STATE["paused"] = True
        log_step("STATE -> paused=True, manual_stop=True", project=proj.name, also_print=False)
        log("⏸ Ручной стоп")
        return {"ok": True}
    if path == "/api/resume":
        _clear_stop_and_wake(proj)
        log_step("STATE -> paused=False, manual_stop=False (пробуждение)", project=proj.name, also_print=False)
        log("▶️ Запуск")
        return {"ok": True}
    if path == "/api/reset_task":
        cur_t = STATE.get("current_task")
        PROCESSED.clear()
        STATE["current_task"] = None
        STATE["task_proj"] = None
        STATE["retries"] = 0
        _clear_stop_and_wake(proj)
        log_step(f"STATE -> reset_task (была задача: {cur_t or 'нет'})", project=proj.name, also_print=False)
        if cur_t:
            log(f"🔄 Перезапуск текущей задачи с нуля: {cur_t}")
        else:
            log("🔄 Сброс шага — запускаю задачу из очереди")
        return {"ok": True}
    if path == "/api/restart":
        log("🔄 Рестарт ядра...")
        def _do_restart():
            time.sleep(0.25)
            bat = Path(__file__).parent / "run_factory.bat"
            no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            if bat.exists():
                subprocess.Popen(["cmd.exe", "/c", str(bat)], cwd=str(bat.parent), creationflags=no_win)
            else:
                subprocess.Popen([sys.executable, str(Path(__file__).parent / "core/autopilot.py")], cwd=str(Path(__file__).parent), creationflags=no_win)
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
        log_step(f"STATE -> переключение активного проекта на '{data['name']}'", project=data["name"], also_print=False)
        log(f"📂 Проект: {data['name']}")
        return {"ok": True}
    if path == "/api/create_proj":
        n = re.sub(r"[^a-zA-Z0-9_-]", "_", data["name"])
        ACTIVE_FILE.write_text(str(PROJECTS_ROOT / n), encoding="utf-8")
        get_project_dir()
        log(f"🆕 Проект: {n}")
        return {"ok": True}
    if path == "/api/save_tasks":
        if proj.name != "ai_helper":
            return {"ok": False, "error": "Добавление задач разрешено только в проект ai_helper"}
        seen, unique_lines = set(), []
        for raw in data.get("tasks", "").splitlines():
            s = raw.strip()
            if not s:
                continue
            if not s.startswith("#"):
                key = normalize_task_key(s)
                if not key or key in seen:
                    continue
                seen.add(key)
            unique_lines.append(s)
        (proj / "tasks.txt").write_text("\n".join(unique_lines) + "\n", encoding="utf-8")
        _clear_stop_and_wake(proj)
        log("💾 Очередь сохранена и мгновенно запущена")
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
        if proj.name != "ai_helper":
            return {"ok": False, "error": "Добавление задач разрешено только в проект ai_helper"}
        f_rel, note = data["file"], data["note"]
        tf = proj / "tasks.txt"
        new_task = f"Сначала прочитай {f_rel} через READ, затем полностью очисти и перепиши его ({note}) через REPLACE_ALL"
        existing = tf.read_text("utf-8") if tf.exists() else ""
        existing_keys = {re.sub(r"\s+", " ", line.strip().lower()) for line in existing.splitlines() if line.strip()}
        if re.sub(r"\s+", " ", new_task.lower()) not in existing_keys:
            tf.write_text(new_task + "\n" + existing, encoding="utf-8")
        _clear_stop_and_wake(proj)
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
        tb = traceback.format_exc()
        log_error(f"Неперехваченная ошибка при обработке {path}", project=proj.name, snippet=tb, also_print=False)
        log(f"💥 ОШИБКА:\n{tb}")
        return {"action": "wait"}
