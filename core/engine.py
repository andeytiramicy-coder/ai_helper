import ast
from datetime import datetime
from pathlib import Path
import re
import sys
from code_indexer import build_project_guide, sync_project_guide
from detailed_logger import format_code_context, log_cmd, log_error, log_step
from factory_kernel import KERNEL
import file_ops
from file_ops import (
    CODE_EXTS,
    apply_patch,
    auto_close_unclosed_blocks,
    detect_stack,
    ensure_project_cwd,
    export_context_doc,
    git_commit,
    init_git_repo,
    parse_project_task,
    write_with_backup,
)
from git_export import git_push_repo_async
from recovery_guard import check_stalled_or_broken, note_sent
from task_queue import append_unique_tasks, get_next_task, mark_task_in_files, normalize_task_key
from text_codec import fix_mojibake
from validator import check_unclosed_tags, clean_markdown, validate_code

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

HELPER_DIR = Path(__file__).parent
ACTIVE_FILE = HELPER_DIR / "active_project.txt"
PROJECTS_ROOT = Path(r"C:\Projects")
DEFAULT_PROJECT = PROJECTS_ROOT / "godot_souls"
CRASH_LOG = HELPER_DIR / "crash_log.txt"
MAX_LINES, MAX_RETRIES = 180, 3

MAX_READ_FILE_CHARS = 12000

BLOCK_RE = re.compile(
    r"===\s*(CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ|ADD_TASKS):\s*([^\n=]+?)\s*===\s*\n((?:(?!===\s*(?:CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ|ADD_TASKS):).)*?)\s*===\s*END\s*===",
    re.DOTALL,
)

SUPPORTED_CMDS = ("READ", "CREATE", "REPLACE_ALL", "PATCH", "APPEND", "UPDATE", "OVERWRITE", "DELETE", "ADD_TASKS")


def validate_ai_response_format(raw_text: str, source: str, task: str) -> str | None:
    """Проверяет строгий протокол ответа ИИ и возвращает диагностику при нарушении."""
    has_code_fence = "```python" in raw_text or "```" in raw_text
    cmd_header_re = re.compile(
        r"===\s*(CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ|ADD_TASKS):\s*([^\n=]+?)\s*==="
    )
    bare_cmd_re = re.compile(
        r"(?m)^\s*(CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ|ADD_TASKS)(?:\s*:\s*|\s+)([^\n=]+)\s*\$"
    )
    has_header = bool(cmd_header_re.search(source))
    has_end = bool(re.search(r"===\s*END\s*===", source))
    has_footer = bool(re.search(r"===\s*(?:NEXT\s*:[^\n=]+|DONE)\s*===", source))

    reasons: list[str] = []
    if not has_code_fence:
        reasons.append("ответ не обёрнут в блок ```python ... ```")
    if not has_header:
        if bare_cmd_re.search(source):
            reasons.append("заголовок команды записан без обрамления `=== КОМАНДА: путь/файл ===`")
        else:
            reasons.append("не найдена команда в формате `=== КОМАНДА: путь/файл ===`")
    if not has_end:
        reasons.append("отсутствует закрывающий маркер `

PROCESSED = set()
LOGS: list[str] = []
WORKERS: dict[str, dict] = {}
STATE = {
    "current_task": None,
    "task_proj": None,
    "queue_proj": None,
    "retries": 0,
    "last_proj": None,
    "last_file": None,
    "modified_py_files": [],
    "paused": False,
    "idle_paused": False,
    "manual_stop": False,
    "manager_req": None,
    "manager_ans": "",
    "workers": WORKERS,
}


def update_worker_status(data: dict, status: str = "online", cooldown_sec: int = 0) -> dict:
    wid = str(data.get("worker_id") or "default_worker").strip()
    provider = str(data.get("provider") or "unknown").strip()
    now_ts = datetime.now().timestamp()
    prev = WORKERS.get(wid, {})
    cd_until = (now_ts + cooldown_sec) if cooldown_sec > 0 else prev.get("cooldown_until", 0)
    if cd_until > now_ts and status != "busy":
        status = "cooldown"
    WORKERS[wid] = {
        "worker_id": wid,
        "provider": provider,
        "status": status,
        "last_seen": datetime.now().strftime("%H:%M:%S"),
        "last_ts": now_ts,
        "cooldown_until": cd_until,
    }
    return WORKERS[wid]


def get_active_workers() -> list[dict]:
    now_ts = datetime.now().timestamp()
    active: list[dict] = []
    for wid, info in list(WORKERS.items()):
        age = now_ts - float(info.get("last_ts", 0))
        if age > 120:
            WORKERS.pop(wid, None)
            continue
        if info.get("cooldown_until", 0) <= now_ts and info.get("status") == "cooldown":
            info["status"] = "online"
        active.append({k: v for k, v in info.items() if k not in ("last_ts", "cooldown_until")})
    return active


def log(msg: str) -> None:
    clean_msg = fix_mojibake(msg)
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {clean_msg}"
    print(line, flush=True)
    LOGS.append(line)
    if len(LOGS) > 120:
        LOGS.pop(0)
    with open(CRASH_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def get_project_dir() -> Path:
    if not ACTIVE_FILE.exists():
        ACTIVE_FILE.write_text(str(DEFAULT_PROJECT), encoding="utf-8")
    raw = fix_mojibake(ACTIVE_FILE.read_text("utf-8").strip())
    p = Path(raw) if raw else DEFAULT_PROJECT
    ensure_project_cwd(p)
    KERNEL.switch_project(p)
    if STATE["last_proj"] != str(p):
        STATE["last_proj"] = str(p)
        if not STATE.get("current_task"):
            STATE["retries"] = 0
        if init_git_repo(p):
            log(f"📦 Git инициализирован в {p.name}")
        export_context_doc(p)
    return p


def _list_project_files(proj: Path) -> str:
    skip = {".git", ".venv", "venv", ".backups", "__pycache__", ".godot", "_archive_trash"}
    files = [
        f.relative_to(proj).as_posix()
        for f in sorted(proj.rglob("*"))
        if f.is_file()
        and not any(part in skip for part in f.parts)
        and f.suffix in CODE_EXTS
        and f.name != "PROJECT_CONTEXT.txt"
    ]
    return ", ".join(files[:40]) or "пока пусто"


def _get_projects_tree() -> str:
    if not PROJECTS_ROOT.exists():
        return "пусто"
    skip = {".git", ".venv", "venv", ".idea", "__pycache__", ".godot", ".backups"}
    lines: list[str] = []
    for d in sorted(PROJECTS_ROOT.iterdir()):
        if d.is_dir() and d.name not in skip:
            files = [
                f.relative_to(d).as_posix()
                for f in sorted(d.rglob("*"))
                if f.is_file() and not any(part in skip for part in f.parts)
            ]
            preview = ", ".join(files[:12]) + (" ..." if len(files) > 12 else "")
            lines.append(f"- {d.name}/ ({len(files)} файлов): {preview}")
    return "\n".join(lines) or "пусто"
def _switch_active_project(target: Path, reason: str = "") -> Path:
    ensure_project_cwd(target)
    KERNEL.switch_project(target)
    prev = str(STATE.get("last_proj") or "")
    if prev != str(target):
        ACTIVE_FILE.write_text(str(target), encoding="utf-8")
        STATE["last_proj"] = str(target)
        if init_git_repo(target):
            log(f"📦 Git инициализирован в {target.name}")
        export_context_doc(target)
        if reason:
            log(f"{reason}: {target.name}")
    return target


def _resolve_target_project(default_proj: Path, task: str, silent: bool = False) -> Path:
    target, _ = parse_project_task(task, default_proj)
    reason = "" if silent else "🔄 Переключение на указанный проект"
    return _switch_active_project(target, reason=reason)


def _find_global_next_task(current_proj: Path, switch_now: bool = False) -> tuple[Path, str] | None:
    nxt = get_next_task(current_proj)
    if nxt:
        STATE["queue_proj"] = str(current_proj)
        target = _resolve_target_project(current_proj, nxt, silent=not switch_now) if switch_now else parse_project_task(nxt, current_proj)[0]
        return target, nxt
    if not PROJECTS_ROOT.exists():
        return None
    skip = file_ops.IGNORE_PROJECTS | file_ops.SKIP_DIRS
    for d in sorted(PROJECTS_ROOT.iterdir(), key=lambda x: x.name.lower()):
        if not d.is_dir() or d.name.startswith(".") or d.name in skip or d == current_proj:
            continue
        t = get_next_task(d)
        if t:
            STATE["queue_proj"] = str(d)
            if switch_now:
                target = _resolve_target_project(d, t, silent=False)
                if target.resolve() == d.resolve():
                    log(f"🌐 Автопереключение на очередь проекта: {target.name}")
            else:
                target = parse_project_task(t, d)[0]
            return target, t
    return None


def start_task_prompt(proj: Path, task: str) -> str:
    target_proj, clean_task = parse_project_task(task, proj)
    _switch_active_project(target_proj, reason="🔄 Переключение на указанный проект")
    STATE["current_task"] = task
    STATE["task_proj"] = str(target_proj)
    STATE["retries"] = 0
    STATE["modified_py_files"] = []
    log(f"▶️ [{target_proj.name}] Старт: {task}")
    return (
        f"Проект: {target_proj.name} ({target_proj})\n"
        f"Стек: {detect_stack(target_proj)}\n"
        f"Файлы проекта: {_list_project_files(target_proj)}\n"
        f"Задача: {clean_task}\n"
        "Отвечай строго 1 командой в блоке ```python ... ``` (READ / CREATE / REPLACE_ALL / APPEND / PATCH), "
        "закрывай === END === и ставь === NEXT: дальше === или === DONE ===."
    )


def _mark_done_everywhere(target_proj: Path, task: str, status: str = "DONE", reason: str = "") -> None:
    mark_task_in_files(target_proj, STATE, task, status, reason)
    q_raw = STATE.get("queue_proj")
    if q_raw:
        q_proj = Path(q_raw)
        if q_proj.resolve() != target_proj.resolve() and q_proj.exists():
            mark_task_in_files(q_proj, STATE, task, status, reason)


def _fail_and_next(proj: Path, reason: str) -> dict:
    cur = STATE.get("current_task")
    if cur:
        last_f = STATE.get("last_file") or "не определён"
        mod_files = ", ".join(STATE.get("modified_py_files") or []) or "нет"
        _mark_done_everywhere(proj, cur, "FAILED", reason)
        log(
            f"❌ [{proj.name}] Задача провалена (попыток: {STATE.get('retries', 0)}/{MAX_RETRIES})\n"
            f"   Задача: {cur}\n"
            f"   Файл: {last_f} | Изменённые .py: {mod_files}\n"
            f"   Причина: {reason}"
        )
    STATE["current_task"] = None
    nxt = _find_global_next_task(proj, switch_now=True)
    if nxt:
        t_proj, t_txt = nxt
        return note_sent({"action": "reply", "text": start_task_prompt(t_proj, t_txt)}, t_txt)
    return {"action": "wait"}


def handle_step(data: dict) -> dict:
    import time as _time
    t_step_start = _time.perf_counter()
    base_proj = get_project_dir()
    raw_text = fix_mojibake(str(data.get("codeBlock") or data.get("text") or data.get("response") or data.get("answer") or ""))
    req_status = str(data.get("status") or ("busy" if raw_text.strip() else "online")).lower()
    cd_sec = int(data.get("cooldown_sec") or (60 if req_status == "cooldown" else 0))
    w_info = update_worker_status(data, status=req_status, cooldown_sec=cd_sec)
    wid = str(w_info.get("worker_id") or data.get("worker_id") or "tab")
    if raw_text.strip():
        log_step(f"Входящий ответ от {wid} (len={len(raw_text)} симв., status={req_status})", project=base_proj.name, also_print=False)
    if w_info.get("status") == "cooldown":
        return {"action": "wait"}

    if STATE.get("manual_stop"):
        STATE["paused"] = True
        update_worker_status(data, status="online")
        return {"action": "wait"}

    if STATE.get("paused") and not STATE.get("idle_paused"):
        update_worker_status(data, status="online")
        return {"action": "wait"}

    if not STATE.get("current_task"):
        nxt = _find_global_next_task(base_proj, switch_now=True)
        if not nxt:
            STATE["idle_paused"] = True
            STATE["paused"] = True
            update_worker_status(data, status="online")
            return {"action": "wait"}
        if STATE.get("idle_paused") or STATE.get("paused"):
            STATE["idle_paused"] = False
            STATE["paused"] = False
            log("⚡ Обнаружены новые задачи — автопробуждение конвейера!")
        t_proj, t_txt = nxt
        if raw_text.strip():
            PROCESSED.add(hash((t_txt, auto_close_unclosed_blocks(raw_text).strip())))
        return note_sent({"action": "reply", "text": start_task_prompt(t_proj, t_txt)}, t_txt)

    task = STATE["current_task"]
    target_proj = _resolve_target_project(base_proj, task, silent=True)
    ensure_project_cwd(target_proj)
    if not raw_text.strip():
        stalled = check_stalled_or_broken("", STATE, PROCESSED, MAX_RETRIES, log, lambda r: _fail_and_next(target_proj, r))
        return stalled or {"action": "wait"}

    source = auto_close_unclosed_blocks(raw_text)
    sig = hash((task, source.strip()))
    if sig in PROCESSED:
        stalled = check_stalled_or_broken(source, STATE, PROCESSED, MAX_RETRIES, log, lambda r: _fail_and_next(target_proj, r), is_duplicate=True)
        return stalled or {"action": "wait"}

    unclosed_err = check_unclosed_tags(source, task)
    if unclosed_err:
        PROCESSED.add(sig)
        STATE["retries"] += 1
        if STATE["retries"] >= MAX_RETRIES:
            return _fail_and_next(target_proj, "ответ обрезался до === END ===")
        return note_sent({"action": "reply", "text": unclosed_err}, task)

    matches = BLOCK_RE.findall(source)
    if not matches:
        if "=== DONE ===" in source:
            PROCESSED.add(sig)
            _mark_done_everywhere(target_proj, task, "DONE")
            STATE["current_task"] = None
            log(f"🎉 Выполнено без правки файлов [{target_proj.name}]: {task}")
            nxt = _find_global_next_task(target_proj, switch_now=True)
            if nxt:
                t_proj, t_txt = nxt
                return note_sent({"action": "reply", "text": start_task_prompt(t_proj, t_txt)}, t_txt)
            STATE["paused"] = True
            log("🏁 Очередь пуста — все задачи выполнены!")
            return {"action": "reply", "text": "🏁 Очередь пуста (0 задач) — все задачи успешно выполнены! Добавляйте следующие и жмите Старт."}
        stalled = check_stalled_or_broken(source, STATE, PROCESSED, MAX_RETRIES, log, lambda r: _fail_and_next(target_proj, r))
        return stalled or {"action": "wait"}

    PROCESSED.add(sig)
    cmd, rel_path, body = matches[-1]
    cmd = cmd.upper().strip()
    rel_path = rel_path.strip()
    ensure_project_cwd(target_proj)
    was_truncated = "=== END ===" not in raw_text

    if cmd == "READ":
        import re
        from code_indexer import read_file_slice

        clean_rel = re.sub(r"\s*[\[\(:]\s*\d+.*$", "", rel_path).strip()
        f = (target_proj / clean_rel).resolve()
        if not f.is_relative_to(target_proj.resolve()) or not f.exists():
            return note_sent({"action": "reply", "text": f"Файл {clean_rel} не найден в {target_proj.name}. Доступные: {_list_project_files(target_proj)}"}, task)

        slice_out = read_file_slice(f, rel_path, default_window=350, max_chars=16000)
        log(f"📖 Прочитан [{target_proj.name}]: {rel_path}")
        return note_sent(
            {
                "action": "reply",
                "text": (
                    f"{slice_out}\n\n"
                    f"Задача: {task}\n"
                    f"• Чтобы прочитать нужный диапазон строк, пиши: === READ: {clean_rel} [start, end] ===\n"
                    f"• Когда нужный кусок прочитан, вноси точечную правку через: === PATCH: {clean_rel} ==="
                ),
            },
            task,
        )

    if cmd == "DELETE":
        f = (target_proj / rel_path).resolve()
        if f.is_relative_to(target_proj.resolve()) and f.exists():
            f.unlink()
            log(f"🗑 Удалён [{target_proj.name}]: {rel_path}")
    elif cmd == "PATCH":
        was_truncated = False
        STATE["last_file"] = rel_path
        ok, err = apply_patch(target_proj, rel_path, body)
        if not ok:
            STATE["retries"] += 1
            snip = " | ".join(ln.strip() for ln in body.strip().splitlines()[:4])[:220]
            log(f"⚠️ [{target_proj.name}] Ошибка PATCH в '{rel_path}' (попытка {STATE['retries']}/{MAX_RETRIES}): {err} | Фрагмент: {snip}")
            if STATE["retries"] >= MAX_RETRIES:
                return _fail_and_next(target_proj, f"PATCH({rel_path}): {err} | Фрагмент: {snip}")
            return note_sent({"action": "reply", "text": f"⚠️ Ошибка PATCH: {err}. Прочитай файл через READ и повтори точный PATCH."}, task)
        if rel_path.endswith(".py"):
            if rel_path not in STATE.setdefault("modified_py_files", []):
                STATE["modified_py_files"].append(rel_path)
            sync_project_guide(target_proj)
        log(f"🩹 Патч применён [{target_proj.name}]: {rel_path}")
    elif cmd in ("CREATE", "REPLACE_ALL", "OVERWRITE", "UPDATE", "APPEND"):
        code = clean_markdown(body)
        append = cmd == "APPEND"
        is_done = ("=== DONE ===" in source) and not was_truncated
        code_lines = code.splitlines()
        STATE["last_file"] = rel_path

        if len(code_lines) > MAX_LINES:
            code = "\n".join(code_lines[:250])
            was_truncated = True
            is_done = False

        ok, err = validate_code(rel_path, code, max_lines=MAX_LINES, check_ast=(is_done and not append))
        if not ok:
            STATE["retries"] += 1
            snip = " | ".join(ln.strip() for ln in code.splitlines()[:3])[:200]
            log(f"⚠️ [{target_proj.name}] Ошибка валидации {cmd} в '{rel_path}' (попытка {STATE['retries']}/{MAX_RETRIES}): {err} | Начало кода: {snip}")
            if STATE["retries"] >= MAX_RETRIES:
                return _fail_and_next(target_proj, f"Валидация {cmd}({rel_path}): {err} | Начало: {snip}")
            return note_sent({"action": "reply", "text": f"⚠️ {err}"}, task)

        write_with_backup(target_proj, rel_path, code, append=append)
        STATE["last_file"] = rel_path
        if rel_path.endswith(".py"):
            if rel_path not in STATE.setdefault("modified_py_files", []):
                STATE["modified_py_files"].append(rel_path)
            sync_project_guide(target_proj)

        if was_truncated:
            tail_preview = "\n".join(code.splitlines()[-3:])
            log(f"✂️ Сохранена часть [{target_proj.name}]: {rel_path} ({len(code.splitlines())} строк), запрашиваю APPEND...")
            export_context_doc(target_proj)
            return note_sent({
                "action": "reply",
                "text": (
                    f"✅ Первая часть {rel_path} сохранена ({len(code.splitlines())} строк), ответ оборвался по длине.\n"
                    f"Последние строки файла:\n```\n{tail_preview}\n```\n"
                    f"Допиши ОСТАТОК файла через === APPEND: {rel_path} === (порцией до 140 строк). "
                    f"Когда файл будет дописан полностью — поставь === DONE ===."
                ),
            }, task)

        if is_done and rel_path.endswith(".py"):
            full_code = (target_proj / rel_path).read_text("utf-8", errors="ignore")
            ok_full, err_full = validate_code(rel_path, full_code, max_lines=9999, check_ast=True)
            if not ok_full:
                return note_sent({"action": "reply", "text": f"⚠️ Итоговый файл {rel_path} содержит ошибку: {err_full}"}, task)

        log(f"✅ Сохранён [{target_proj.name}]: {rel_path}")

    export_context_doc(target_proj)
    git_commit(target_proj, f"ai: {cmd} {rel_path}")

    if "=== DONE ===" in source and not was_truncated:
        py_files = list(dict.fromkeys(STATE.get("modified_py_files", [])))
        if rel_path.endswith(".py") and cmd != "DELETE" and rel_path not in py_files:
            py_files.append(rel_path)
        for py_rel in py_files:
            py_path = (target_proj / py_rel).resolve()
            if not py_path.is_file():
                continue
            try:
                ast.parse(py_path.read_text("utf-8", errors="ignore"), filename=py_rel)
            except SyntaxError as exc:
                err_hint = f"{py_rel}:{exc.lineno or '?'}:{exc.offset or '?'} — {exc.msg}"
                STATE["retries"] += 1
                if STATE["retries"] >= MAX_RETRIES:
                    return _fail_and_next(target_proj, f"SyntaxError в {err_hint}")
                return note_sent(
                    {
                        "action": "reply",
                        "text": f"⚠️ DONE отклонён: синтаксическая ошибка в {err_hint}. Исправь файл через PATCH или REPLACE_ALL и повтори === DONE ===.",
                    },
                    task,
                )
        STATE["modified_py_files"] = []
        _mark_done_everywhere(target_proj, task, "DONE")
        STATE["current_task"] = None
        log(f"🎉 Выполнено [{target_proj.name}]: {task}")
        git_push_repo_async(target_proj, log)
        nxt = _find_global_next_task(target_proj, switch_now=True)
        if nxt:
            t_proj, t_txt = nxt
            return note_sent({"action": "reply", "text": start_task_prompt(t_proj, t_txt)}, t_txt)
        STATE["idle_paused"] = True
        STATE["paused"] = True
        log("🏁 Очередь пуста — все задачи выполнены (ожидание новых задач)!")
        return {"action": "reply", "text": "🏁 Очередь пуста (0 задач) — все задачи успешно выполнены! Добавляйте следующие и жмите Старт."}

    return note_sent({"action": "reply", "text": f"✅ {cmd} {rel_path} выполнен. Продолжай задачу ({task}) или завершай с === DONE ===."}, task)
