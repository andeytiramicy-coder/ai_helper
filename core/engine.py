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

_EQ3 = "=" * 3
_END_TAG = f"{_EQ3} END {_EQ3}"
_DONE_TAG = f"{_EQ3} DONE {_EQ3}"

BLOCK_RE = re.compile(
    r"===\s*(CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ|ADD_TASKS):\s*([^\n=]+?)\s*===\s*\n((?:(?!===\s*(?:CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ|ADD_TASKS):).)*?)\s*===\s*END\s*===",
    re.DOTALL,
)

SUPPORTED_CMDS = ("READ", "CREATE", "REPLACE_ALL", "PATCH", "APPEND", "UPDATE", "OVERWRITE", "DELETE", "ADD_TASKS")


def validate_ai_response_format(raw_text: str, source: str, task: str, from_code_block: bool = False) -> str | None:
    bt = chr(96) * 3
    eq3 = "=" * 3
    end_tag = f"{eq3} END {eq3}"
    done_tag = f"{eq3} DONE {eq3}"
    has_fence = from_code_block or (bt in raw_text)
    has_hdr = bool(re.search(r"===\s*(?:CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ|ADD_TASKS):\s*[^\r\n=]+?\s*===", source))
    end_m = re.search(r"===\s*END\s*===", source)
    has_end = bool(end_m)
    tail_after = source[end_m.end():] if end_m else ""
    has_ftr = bool(re.search(r"===\s*(?:NEXT\s*:[^\r\n=]+|DONE)\s*===", tail_after if has_end else source))
    if has_end and not has_ftr:
        return (
            f"?????? ???????: ?????? {end_tag}, ?? ??????????? ??????????? ??? {eq3} NEXT: ... {eq3} ??? {done_tag}. ??????: {task}\n"
            f"{bt}python\n{eq3} READ: ????/????.py {eq3}\n{end_tag}\n{eq3} NEXT: ?????? {eq3}\n{bt}"
        )
    reasons = []
    if not has_fence:
        reasons.append("??? ????? " + bt + "python")
    if not has_hdr:
        reasons.append(f"??? ????????? {eq3} ???????: ???? {eq3}")
    if not has_end:
        reasons.append(f"??? {end_tag}")
    if not has_ftr:
        reasons.append(f"??? {eq3} NEXT: ... {eq3} ??? {done_tag}")
    if not reasons and BLOCK_RE.search(source):
        return None
    if not reasons:
        reasons.append("???????? ????????? ?????")
    return (
        f"?????? ???????: {'; '.join(reasons)}. ??????: {task}\n"
        f"{bt}python\n{eq3} READ: ????/????.py {eq3}\n{end_tag}\n{eq3} NEXT: ?????? {eq3}\n{bt}"
    )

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
        f"Отвечай строго 1 командой в блоке ```python ... ``` (READ / CREATE / REPLACE_ALL / APPEND / PATCH), "
        f"закрывай {_END_TAG} и ставь {_EQ3} NEXT: дальше {_EQ3} или {_DONE_TAG}."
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


def _build_truncation_advice(rel_path: str | None = None, saved_lines: int = 0, tail_preview: str = "") -> str:
    target_hint = f"{rel_path}" if rel_path else "путь/файл.py"
    bt = chr(96) * 3
    header = (
        f"✅ Первая часть {rel_path} сохранена ({saved_lines} строк), но блок оборвался по длине (нет {_END_TAG} или превышен лимит {MAX_LINES} строк).\n"
        f"Последние строки файла:\n{bt}\n{tail_preview}\n{bt}\n"
        if rel_path and saved_lines > 0
        else f"⚠️ Ответ оборвался по длине (нет {_END_TAG} или превышен лимит {MAX_LINES} строк).\n"
    )
    return (
        f"{header}"
        f"Чтобы уложиться в лимит, выбери один из вариантов:\n"
        f"1) Разбей код на два отдельных файла (вынеси часть логики в отдельный модуль через {_EQ3} CREATE: новый_модуль.py {_EQ3} и импортируй его);\n"
        f"2) Пиши файл по частям через {_EQ3} CREATE: {target_hint} {_EQ3} + {_EQ3} APPEND: {target_hint} {_EQ3} (порциями до 140 строк);\n"
        f"3) Для небольших изменений существующего файла используй точечный {_EQ3} PATCH: {target_hint} {_EQ3}.\n"
        f"Когда работа будет полностью завершена — поставь {_DONE_TAG}."
    )
def handle_step(data: dict) -> dict:
    import time as _time
    t_step_start = _time.perf_counter()
    base_proj = get_project_dir()
    code_block_raw = str(data.get("codeBlock") or "")
    from_code_block = bool(code_block_raw.strip())
    code_block_raw = str(data.get("codeBlock") or "")
    from_code_block = bool(code_block_raw.strip())
    raw_text = fix_mojibake(code_block_raw or str(data.get("text") or data.get("response") or data.get("answer") or ""))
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

    has_raw_end = bool(re.search(r"===\s*END\s*===", raw_text))
    if has_raw_end:
        fmt_err = validate_ai_response_format(raw_text, raw_text, task, from_code_block=from_code_block)
        if fmt_err:
            sig_raw = hash((task, raw_text.strip()))
            PROCESSED.add(sig_raw)
            STATE["retries"] += 1
            if STATE["retries"] >= MAX_RETRIES:
                return _fail_and_next(target_proj, fmt_err.splitlines()[0])
            return note_sent({"action": "reply", "text": fmt_err}, task)

    eq3 = "=" * 3
    end_tag = f"{eq3} END {eq3}"
    done_tag = f"{eq3} DONE {eq3}"
    trunc_advice = (
        f"????? ????????? ? ?????, ?????? ???? ?? ?????????:\n"
        f"1) ?????? ??? ?? ??? ????????? ????? (?????? ????? ?????? ? ????? ?????? ????? {eq3} CREATE: ?????_??????.py {eq3} ? ?????????? ???);\n"
        f"2) ???? ???? ?? ?????? ????? {eq3} CREATE: ????/????.py {eq3} + {eq3} APPEND: ????/????.py {eq3} (???????? ?? 140 ?????);\n"
        f"3) ??? ????????? ????????? ????????????? ????? ????????? ???????? {eq3} PATCH: ????/????.py {eq3}."
    )
    has_raw_end = bool(re.search(r"===\s*END\s*===", raw_text))
    if has_raw_end:
        fmt_err = validate_ai_response_format(raw_text, raw_text, task, from_code_block=from_code_block)
        if fmt_err:
            PROCESSED.add(hash((task, raw_text.strip())))
            STATE["retries"] += 1
            if STATE["retries"] >= MAX_RETRIES:
                return _fail_and_next(target_proj, fmt_err.splitlines()[0])
            return note_sent({"action": "reply", "text": fmt_err}, task)

    source = auto_close_unclosed_blocks(raw_text)
    sig = hash((task, source.strip()))
    if sig in PROCESSED:
        stalled = check_stalled_or_broken(source, STATE, PROCESSED, MAX_RETRIES, log, lambda r: _fail_and_next(target_proj, r), is_duplicate=True)
        return stalled or {"action": "wait"}

    if not has_raw_end and done_tag not in raw_text:
        fmt_err = validate_ai_response_format(raw_text, source, task, from_code_block=from_code_block)
        if fmt_err:
            PROCESSED.add(sig)
            STATE["retries"] += 1
            if STATE["retries"] >= MAX_RETRIES:
                return _fail_and_next(target_proj, f"????? ????????? ?? ????? (??? {end_tag})")
            return note_sent({"action": "reply", "text": f"?? ????? ????????? ?? ????? (??? {end_tag}).\n{trunc_advice}\n\n{fmt_err}"}, task)

    unclosed_err = check_unclosed_tags(source, task)
    if unclosed_err:
        PROCESSED.add(sig)
        STATE["retries"] += 1
        if STATE["retries"] >= MAX_RETRIES:
            return _fail_and_next(target_proj, f"????? ????????? ?? {end_tag}")
        return note_sent({"action": "reply", "text": f"{unclosed_err}\n\n{trunc_advice}"}, task)
    matches = BLOCK_RE.findall(source)
    if not matches:
        if _DONE_TAG in source:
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
    was_truncated = not has_raw_end

    if cmd == "READ":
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
                    f"• Чтобы прочитать нужный диапазон строк, пиши: {_EQ3} READ: {clean_rel} [start, end] {_EQ3}\n"
                    f"• Когда нужный кусок прочитан, вноси точечную правку через: {_EQ3} PATCH: {clean_rel} {_EQ3}"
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
        if was_truncated:
            saved_cnt = len(code.splitlines())
            tail_preview = "\n".join(code.splitlines()[-3:])
            bt = chr(96) * 3
            log(f"?? ????????? ????? [{target_proj.name}]: {rel_path} ({saved_cnt} ?????), ????????? ???????? ???????????...")
            export_context_doc(target_proj)
            return note_sent({
                "action": "reply",
                "text": (
                    f"? ?????? ????? {rel_path} ????????? ({saved_cnt} ?????), ?? ???? ????????? ?? ????? (??? {end_tag} ??? ???????? ????? {MAX_LINES} ?????).\n"
                    f"????????? ?????? ?????:\n{bt}\n{tail_preview}\n{bt}\n"
                    f"{trunc_advice}\n"
                    f"????? ???? ????? ????? ????????? ? ??????? {done_tag}."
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

    if _DONE_TAG in source and not was_truncated:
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
                        "text": f"⚠️ DONE отклонён: синтаксическая ошибка в {err_hint}. Исправь файл через PATCH или REPLACE_ALL и повтори {_DONE_TAG}.",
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

    return note_sent({"action": "reply", "text": f"✅ {cmd} {rel_path} выполнен. Продолжай задачу ({task}) или завершай с {_DONE_TAG}."}, task)
