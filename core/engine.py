
# --- SAFE_STDIO_FIX ---
import os as _os, sys as _sys
for _sn in ('stdout', 'stderr'):
    try:
        getattr(_sys, _sn).write(' \b')
        getattr(_sys, _sn).flush()
    except Exception:
        setattr(_sys, _sn, open(_os.devnull, 'w', encoding='utf-8', errors='replace'))
# --- END_SAFE_STDIO_FIX ---
import ast
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from code_indexer import build_architecture_brief, build_project_guide, read_file_slice, sync_project_guide
from core.core_sandbox import CoreTransactionError, core_safe_transaction
from detailed_logger import format_code_context, log_cmd, log_error, log_step, log_tokens_step, log_tokens_summary
from token_tracker import TRACKER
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
from git_export import auto_commit_verified, git_push_repo_async
from recovery_guard import check_stalled_or_broken, clear_stale_dedup, note_sent, should_log_wake
from task_queue import append_unique_tasks, get_next_task, mark_task_in_files, normalize_task_key
from text_codec import fix_mojibake
from validator import check_unclosed_tags, clean_markdown, validate_code

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

HELPER_DIR = Path(__file__).resolve().parent.parent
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
    raw_end_m = re.search(r"===\s*END\s*===", raw_text or "")
    raw_tail = (raw_text or "")[raw_end_m.end():] if raw_end_m else (raw_text or "")
    combined_tail = f"{tail_after}\n{raw_tail}"
    has_ftr = bool(re.search(r"===\s*(?:NEXT\s*:[^\r\n=]+|DONE)\s*===", combined_tail if has_end else f"{source}\n{raw_text or ''}"))
    if has_end and not has_ftr:
        return (
            f"Ошибка формата: найден {end_tag}, но отсутствует завершающий тег {eq3} NEXT: дальше {eq3} или {done_tag}. Задача: {task}\n"
            f"{bt}python\n{eq3} READ: путь/файл.py {eq3}\n{end_tag}\n{eq3} NEXT: дальше {eq3}\n{bt}"
        )
    reasons = []
    if not has_fence:
        reasons.append("нет блока " + bt + "python")
    if not has_hdr:
        reasons.append(f"нет заголовка {eq3} КОМАНДА: файл {eq3}")
    if not has_end:
        reasons.append(f"нет {end_tag}")
    if not has_ftr:
        reasons.append(f"нет {eq3} NEXT: дальше {eq3} или {done_tag}")
    if not reasons and BLOCK_RE.search(source):
        return None
    if not reasons:
        reasons.append("неверная структура блока")
    return (
        f"Ошибка формата: {'; '.join(reasons)}. Задача: {task}\n"
        f"{bt}python\n{eq3} READ: путь/файл.py {eq3}\n{end_tag}\n{eq3} NEXT: дальше {eq3}\n{bt}"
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
    "last_prompt_text": "",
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
    try:
        print(line, flush=True)
    except Exception:
        pass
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


MAX_PATCH_LINES = 220


def _find_large_mentioned_py(target_proj: Path, clean_task: str, limit: int = MAX_PATCH_LINES) -> list[tuple[str, int]]:
    large: list[tuple[str, int]] = []
    seen: set[str] = set()
    root_resolved = target_proj.resolve()
    for m in re.finditer(r"([A-Za-z0-9_./\\-]+\.py)\b", clean_task, re.IGNORECASE):
        raw_rel = m.group(1).replace("\\", "/").lstrip("./")
        if raw_rel in seen:
            continue
        seen.add(raw_rel)
        cand = (target_proj / raw_rel).resolve()
        if cand.is_relative_to(root_resolved) and cand.is_file():
            try:
                line_cnt = len(cand.read_text(encoding="utf-8", errors="ignore").splitlines())
            except Exception:
                line_cnt = 0
            if line_cnt > limit:
                large.append((raw_rel, line_cnt))
    return large


def _extract_mentioned_files_context(target_proj: Path, clean_task: str) -> str:
    found_paths: list[str] = []
    seen: set[str] = set()
    root_resolved = target_proj.resolve()
    for m in re.finditer(r"([A-Za-z0-9_./\\-]+\.(?:py|js|json|html|css))\b", clean_task, re.IGNORECASE):
        raw_rel = m.group(1).replace("\\", "/").lstrip("./")
        if raw_rel in seen:
            continue
        seen.add(raw_rel)
        cand = (target_proj / raw_rel).resolve()
        if cand.is_relative_to(root_resolved) and cand.is_file():
            found_paths.append(raw_rel)
    if not found_paths:
        return ""
    blocks: list[str] = []
    budget = 14000
    for rel in found_paths[:4]:
        if budget <= 500:
            break
        slice_txt = read_file_slice(target_proj / rel, rel, default_window=260, max_chars=min(7000, budget))
        blocks.append(slice_txt)
        budget -= len(slice_txt)
    return "\n\n".join(blocks)


def start_task_prompt(proj: Path, task: str) -> str:
    target_proj, clean_task = parse_project_task(task, proj)
    _switch_active_project(target_proj, reason="🔄 Переключение на указанный проект")
    STATE["current_task"] = task
    STATE["task_proj"] = str(target_proj)
    STATE["retries"] = 0
    STATE["modified_py_files"] = []
    log(f"▶️ [{target_proj.name}] Старт: {task}")
    stack_str = detect_stack(target_proj)
    try:
        sync_project_guide(target_proj)
    except Exception:
        pass
    arch_brief = build_architecture_brief(target_proj, stack_str=stack_str)
    preloaded_files = _extract_mentioned_files_context(target_proj, clean_task)
    if preloaded_files:
        files_section = f"Предзагруженные файлы из задачи:\n{preloaded_files}"
    else:
        files_section = f"Файлы проекта: {_list_project_files(target_proj)}"
    large_py = _find_large_mentioned_py(target_proj, clean_task)
    size_guard_note = ""
    if large_py:
        files_info = ", ".join(f"{rel} ({cnt} стр.)" for rel, cnt in large_py)
        size_guard_note = (
            f"\n⚠️ Файл > {MAX_PATCH_LINES} строк ({files_info}): запрещено дописывать в него новые функции/классы, "
            "вынеси новый код в отдельный модуль через CREATE и подключи одной строкой импорта."
        )
    prompt_out = (
        f"Проект: {target_proj.name} ({target_proj})\n"
        f"Стек: {stack_str}\n"
        f"{arch_brief}\n"
        f"{files_section}\n"
        f"Задача: {clean_task}\n"
        f"Отвечай строго 1 командой в блоке ```python ... ``` (READ / CREATE / REPLACE_ALL / APPEND / PATCH), "
        f"закрывай {_END_TAG} и ставь {_EQ3} NEXT: дальше {_EQ3} или {_DONE_TAG}."
        f"{size_guard_note}"
    )
    STATE["last_prompt_text"] = prompt_out
    return prompt_out


def _mark_done_everywhere(target_proj: Path, task: str, status: str = "DONE", reason: str = "") -> None:
    mark_task_in_files(target_proj, STATE, task, status, reason)
    q_raw = STATE.get("queue_proj")
    if q_raw:
        q_proj = Path(q_raw)
        if q_proj.resolve() != target_proj.resolve() and q_proj.exists():
            mark_task_in_files(q_proj, STATE, task, status, reason)
    summary = TRACKER.finish_task(target_proj.name, task, status=status)
    if summary:
        log_tokens_summary(summary, project=target_proj.name, also_print=True)


def _strip_err_tail(t: str) -> str:
    for m in ('(?????? ???????:', '(ERROR:', '(WARNING:', '(???????:'):
        idx = t.find(m)
        if idx != -1:
            t = t[:idx].rstrip()
    return t

def _fail_and_next(proj: Path, reason: str) -> dict:
    reason = _strip_err_tail(str(reason)).split('. ??????:')[0].split('Task:')[0][:90].strip()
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
def _run_project_post_test(target_proj: Path, modified_py: list[str]) -> tuple[bool, str]:
    t0 = time.perf_counter()
    stack = (detect_stack(target_proj) or "").lower()
    checks: list[tuple[str, list[str]]] = []

    has_py = (
        "python" in stack
        or bool(modified_py)
        or any(target_proj.glob("*.py"))
        or (target_proj / "core").is_dir()
    )
    if has_py:
        for py_rel in modified_py:
            py_path = (target_proj / py_rel).resolve()
            if py_path.is_file():
                try:
                    ast.parse(py_path.read_text("utf-8", errors="ignore"), filename=py_rel)
                except SyntaxError as exc:
                    err_hint = f"{py_rel}:{exc.lineno or '?'}:{exc.offset or '?'} — {exc.msg}"
                    ctx = format_code_context(py_path, exc.lineno)
                    return False, f"SyntaxError в {err_hint}\n{ctx}"
        has_tests = (target_proj / "tests").is_dir() or any(target_proj.rglob("test_*.py"))
        if has_tests:
            checks.append(("pytest", [sys.executable, "-m", "pytest", "-q", "--tb=short"]))
        elif modified_py:
            checks.append(("py_compile", [sys.executable, "-m", "py_compile", *modified_py]))

    if (target_proj / "pom.xml").is_file() and shutil.which("mvn"):
        checks.append(("maven", ["mvn", "-q", "test-compile"]))
    elif (target_proj / "build.gradle").is_file() or (target_proj / "build.gradle.kts").is_file():
        gradle_cmd = "gradlew.bat" if (target_proj / "gradlew.bat").is_file() else shutil.which("gradle")
        if gradle_cmd:
            checks.append(("gradle", [str(gradle_cmd), "compileJava", "--quiet"]))

    pkg_json = target_proj / "package.json"
    if pkg_json.is_file() and shutil.which("npm"):
        try:
            pkg = json.loads(pkg_json.read_text("utf-8", errors="ignore"))
            scripts = pkg.get("scripts") or {}
            if "test" in scripts and "no test specified" not in str(scripts["test"]):
                checks.append(("npm test", ["npm", "test", "--", "--watchAll=false"]))
            elif "build" in scripts:
                checks.append(("npm build", ["npm", "run", "build"]))
        except Exception as exc:
            return False, f"Ошибка чтения package.json: {exc}"

    if not checks:
        return True, ""

    for name, cmd_args in checks:
        log_cmd(f"Пост-тест [{name}]: {' '.join(cmd_args)}", project=target_proj.name, also_print=True)
        try:
            proc = subprocess.run(
                cmd_args,
                cwd=str(target_proj),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=90,
            )
        except subprocess.TimeoutExpired:
            elapsed = (time.perf_counter() - t0) * 1000
            log_error(f"Пост-тест [{name}] превысил таймаут 90с", project=target_proj.name, elapsed_ms=elapsed, also_print=True)
            return False, f"Пост-тест '{name}' завис и был прерван по таймауту 90 секунд."
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000
            log_error(f"Сбой запуска пост-теста [{name}]: {exc}", project=target_proj.name, elapsed_ms=elapsed, also_print=True)
            return False, f"Ошибка запуска проверки '{name}': {exc}"

        if proc.returncode != 0:
            raw_out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
            if name == "pytest" and "No module named pytest" in raw_out:
                continue
            lines = [ln for ln in raw_out.splitlines() if ln.strip()]
            tail = "\n".join(lines[-35:]) if lines else f"Код возврата {proc.returncode}"
            elapsed = (time.perf_counter() - t0) * 1000
            log_error(f"Пост-тест [{name}] провален (rc={proc.returncode})", project=target_proj.name, elapsed_ms=elapsed, snippet=tail, also_print=True)
            return False, f"Проверка '{name}' упала (код {proc.returncode}):\n{tail}"

    elapsed = (time.perf_counter() - t0) * 1000
    log_step(f"Пост-тест пройден ({', '.join(n for n, _ in checks)})", project=target_proj.name, elapsed_ms=elapsed, also_print=True)
    return True, ""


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
    t_step_start = time.perf_counter()
    base_proj = get_project_dir()
    code_block_raw = str(data.get("codeBlock") or "")
    from_code_block = bool(code_block_raw.strip())
    raw_text = fix_mojibake(code_block_raw or str(data.get("text") or data.get("response") or data.get("answer") or ""))
    req_status = str(data.get("status") or ("busy" if raw_text.strip() else "online")).lower()
    cd_sec = int(data.get("cooldown_sec") or (60 if req_status == "cooldown" else 0))
    w_info = update_worker_status(data, status=req_status, cooldown_sec=cd_sec)
    wid = str(w_info.get("worker_id") or data.get("worker_id") or "tab")
    if wid in ("default_worker", "test_worker"):
        return {"action": "wait"}

    if raw_text.strip():
        from core.response_guard import is_echoed_format_error
        if is_echoed_format_error(raw_text, code_block_raw):
            log_step(f"Игнорировано эхо собственной ошибки формата от {wid}", project=base_proj.name, also_print=True)
            update_worker_status(data, status="online")
            return {"action": "wait"}
        preview = raw_text.strip().splitlines()[0][:90]
        log_step(f"Входящий шаг от {wid} (len={len(raw_text)}, head='{preview}')", project=base_proj.name, also_print=True)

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
        full_chat_text = fix_mojibake(str(data.get("text") or data.get("response") or data.get("answer") or ""))
        if raw_text.strip() or full_chat_text.strip():
            from core.parser import extract_command
            parsed_idle = extract_command(full_chat_text or raw_text, code_block_raw)
            i_cmd = ""
            i_rel = ""
            i_body = ""
            if parsed_idle and parsed_idle.get("cmd"):
                i_cmd = str(parsed_idle["cmd"]).upper().strip()
                i_rel = str(parsed_idle.get("rel_path") or "").strip()
                i_body = str(parsed_idle.get("body") or "")
            else:
                idle_src = auto_close_unclosed_blocks(full_chat_text or raw_text)
                idle_matches = BLOCK_RE.findall(idle_src)
                if idle_matches:
                    i_cmd, i_rel, i_body = idle_matches[-1]
                    i_cmd = i_cmd.upper().strip()
                    i_rel = i_rel.strip()
            if i_cmd == "ADD_TASKS":
                new_lines = [
                    ln.strip()
                    for ln in i_body.splitlines()
                    if ln.strip()
                    and not ln.strip().startswith("#")
                    and not re.match(r"^===\s*(?:END|DONE|NEXT(?:\s*:[^\r\n=]*)?)\s*===$", ln.strip())
                ]
                added = append_unique_tasks(base_proj, new_lines, default_project=i_rel or base_proj.name)
                STATE["idle_paused"] = False
                STATE["paused"] = False
                STATE["manual_stop"] = False
                for flg in ("STOP.flag", "PAUSE.flag", "pause.flag"):
                    fp = HELPER_DIR / flg
                    if fp.exists():
                        try:
                            fp.unlink()
                        except Exception:
                            pass
                if added > 0:
                    log(f"🧩 Принято {added} задач из чата — автопробуждение конвейера!")
                    nxt_added = _find_global_next_task(base_proj, switch_now=True)
                    if nxt_added:
                        t_proj, t_txt = nxt_added
                        return note_sent({"action": "reply", "text": start_task_prompt(t_proj, t_txt)}, t_txt)
            elif i_cmd in ("CREATE", "PATCH", "APPEND", "REPLACE_ALL", "OVERWRITE", "UPDATE", "DELETE"):
                log_step(f"Игнорирована команда {i_cmd} ({i_rel}): нет активной задачи", project=base_proj.name, also_print=True)
                return {"action": "wait"}

        nxt = _find_global_next_task(base_proj, switch_now=True)
        if not nxt:
            STATE["idle_paused"] = True
            STATE["paused"] = True
            update_worker_status(data, status="online")
            return {"action": "wait"}
        t_proj, t_txt = nxt
        clear_stale_dedup(t_txt, PROCESSED, timeout=20.0)
        if STATE.get("idle_paused") or STATE.get("paused"):
            STATE["idle_paused"] = False
            STATE["paused"] = False
            if should_log_wake(t_txt, cooldown=20.0):
                log("⚡ Обнаружены новые задачи — автопробуждение конвейера!")
        elif str(data.get("action") or "").lower() == "watcher_ping":
            if not should_log_wake(t_txt, cooldown=20.0):
                update_worker_status(data, status="online")
                return {"action": "wait"}
            log("⚡ Обнаружены новые задачи при простое — пробуждение конвейера!")
        if raw_text.strip():
            PROCESSED.add(hash((t_txt, auto_close_unclosed_blocks(raw_text).strip())))
        return note_sent({"action": "reply", "text": start_task_prompt(t_proj, t_txt)}, t_txt)

    task = STATE["current_task"]
    target_proj = _resolve_target_project(base_proj, task, silent=(wid == "pytest_unit_worker"))
    if wid != "pytest_unit_worker":
        ensure_project_cwd(target_proj)
    if not raw_text.strip():
        stalled = check_stalled_or_broken("", STATE, PROCESSED, MAX_RETRIES, log, lambda r: _fail_and_next(target_proj, r))
        return stalled or {"action": "wait"}

    has_raw_end = bool(re.search(r"===\s*END\s*===", raw_text))
    if has_raw_end:
        fmt_err = validate_ai_response_format(raw_text, raw_text, task, from_code_block=from_code_block)
        if fmt_err:
            log_error(f"Отклонено по формату: {fmt_err.splitlines()[0]}", project=target_proj.name, also_print=True)
            PROCESSED.add(hash((task, raw_text.strip())))
            STATE["retries"] += 1
            if STATE["retries"] >= MAX_RETRIES:
                return _fail_and_next(target_proj, fmt_err.splitlines()[0])
            return note_sent({"action": "reply", "text": fmt_err}, task)

    source = auto_close_unclosed_blocks(raw_text)
    sig = hash((task, source.strip()))
    m_pre = BLOCK_RE.findall(source)
    target_missing = False
    if m_pre:
        c_pre, p_pre, _ = m_pre[-1]
        if c_pre.upper().strip() in ("CREATE", "REPLACE_ALL", "OVERWRITE"):
            target_missing = not (target_proj / p_pre.strip()).exists()
    if sig in PROCESSED and not target_missing:
        log_step(f"Отклонено как дубликат от {wid}", project=target_proj.name, also_print=True)
        stalled = check_stalled_or_broken(source, STATE, PROCESSED, MAX_RETRIES, log, lambda r: _fail_and_next(target_proj, r), is_duplicate=True)
        return stalled or {"action": "wait"}


    trunc_advice = _build_truncation_advice()
    if not has_raw_end and _DONE_TAG not in raw_text:
        log_error("Отклонено: ответ оборван (нет === END ===)", project=target_proj.name, also_print=True)
        PROCESSED.add(sig)
        STATE["retries"] += 1
        if STATE["retries"] >= MAX_RETRIES:
            return _fail_and_next(target_proj, f"Ответ оборвался по длине (нет {_END_TAG})")
        return note_sent({"action": "reply", "text": f"⚠️ Ответ оборвался по длине (нет {_END_TAG}).\n{trunc_advice}"}, task)

    unclosed_err = check_unclosed_tags(source, task)
    if unclosed_err:
        log_error(f"Отклонено (незакрытые теги): {unclosed_err.splitlines()[0]}", project=target_proj.name, also_print=True)
        PROCESSED.add(sig)
        STATE["retries"] += 1
        if STATE["retries"] >= MAX_RETRIES:
            return _fail_and_next(target_proj, f"Ответ оборвался до {_END_TAG}")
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
            STATE["idle_paused"] = True
            STATE["paused"] = True
            log("🏁 Очередь пуста — все задачи выполнены!")
            return {"action": "reply", "text": "🏁 Очередь пуста (0 задач) — все задачи успешно выполнены! Добавляйте следующие и жмите Старт."}
        stalled = check_stalled_or_broken(source, STATE, PROCESSED, MAX_RETRIES, log, lambda r: _fail_and_next(target_proj, r))
        return stalled or {"action": "wait"}

    PROCESSED.add(sig)
    cmd, rel_path, body = matches[-1]
    cmd = cmd.upper().strip()
    rel_path = rel_path.strip()
    is_done = bool(_DONE_TAG in source and has_raw_end)
    STATE["last_file"] = rel_path
    ensure_project_cwd(target_proj)
    log_cmd(f"Команда {cmd} -> {rel_path} (done={is_done})", project=target_proj.name, file=rel_path, also_print=True)
    _tok_cat = "FILE_READ" if cmd == "READ" else ("PATCH_CODE" if cmd in ("CREATE", "PATCH", "APPEND", "REPLACE_ALL", "OVERWRITE", "UPDATE", "DELETE") else "OTHER")
    _tok_rec = TRACKER.record_step(
        worker_id=wid,
        project=target_proj.name,
        task=task,
        category=_tok_cat,
        prompt_text=str(STATE.get("last_prompt_text") or ""),
        response_text=raw_text,
        thinking_text=str(data.get("thinking") or data.get("thoughts") or ""),
        gen_duration_ms=float(data.get("gen_duration_ms") or 0),
        target_file=rel_path,
        is_read=(cmd == "READ"),
        is_error=False,
    )
    log_tokens_step(_tok_rec, project=target_proj.name, also_print=True)

    if cmd == "READ":
        read_targets = [
            m_rel.strip()
            for m_cmd, m_rel, _ in matches
            if m_cmd.upper().strip() == "READ" and m_rel.strip()
        ]
        if not read_targets:
            read_targets = [rel_path]
        seen_reads: set[str] = set()
        unique_reads: list[str] = []
        for rt in read_targets:
            if rt not in seen_reads:
                seen_reads.add(rt)
                unique_reads.append(rt)

        root_resolved = target_proj.resolve()
        slices: list[str] = []
        missing: list[str] = []
        per_file_chars = max(4000, 18000 // max(1, len(unique_reads)))
        for rt in unique_reads:
            clean_rel = re.sub(r"\s*[\[\(:]\s*\d+.*$", "", rt).strip()
            f = (target_proj / clean_rel).resolve()
            if not f.is_relative_to(root_resolved) or not f.exists():
                missing.append(clean_rel)
                continue
            slices.append(read_file_slice(f, rt, default_window=350, max_chars=per_file_chars))
            log(f"📖 Прочитан [{target_proj.name}]: {rt}")

        if not slices:
            miss_str = ", ".join(missing) or rel_path
            return note_sent(
                {"action": "reply", "text": f"Файл(ы) {miss_str} не найдены в {target_proj.name}. Доступные: {_list_project_files(target_proj)}"},
                task,
            )

        miss_note = f"\n⚠️ Не найдены: {', '.join(missing)}" if missing else ""
        reply_read = (
            f"{chr(10).join(slices)}{miss_note}\n\n"
            f"Задача: {task}\n"
            f"Продолжай: дочитай нужные строки ({_EQ3} READ: файл [start, end] {_EQ3}) или вноси правку ({_EQ3} PATCH/CREATE/REPLACE_ALL {_EQ3})."
        )
        STATE["last_prompt_text"] = reply_read
        return note_sent({"action": "reply", "text": reply_read}, task)

    if cmd == "ADD_TASKS":
        new_lines = [ln.strip() for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        added = append_unique_tasks(target_proj, new_lines, default_project=rel_path or target_proj.name)
        _mark_done_everywhere(target_proj, task, "SKIPPED", f"разбита на {added} подзадач")
        STATE["current_task"] = None
        log(f"🧩 Задача разбита на {added} подзадач [{target_proj.name}]")
        nxt = _find_global_next_task(target_proj, switch_now=True)
        if nxt:
            t_proj, t_txt = nxt
            return note_sent({"action": "reply", "text": start_task_prompt(t_proj, t_txt)}, t_txt)
        return {"action": "wait"}

    norm_rel = rel_path.replace("\\", "/").lstrip("./")
    is_core_edit = norm_rel.startswith(("core/", "guards/"))

    def _apply_file_mutation() -> dict | None:
        if cmd == "DELETE":
            f = (target_proj / rel_path).resolve()
            if f.is_relative_to(target_proj.resolve()) and f.is_file():
                f.unlink()
                log(f"🗑 Удалён [{target_proj.name}]: {rel_path}")
        elif cmd == "PATCH":
            ok_p, msg_p = apply_patch(target_proj, rel_path, body)
            if not ok_p:
                log_error(f"Ошибка PATCH в '{rel_path}': {msg_p}", project=target_proj.name, file=rel_path, also_print=True)
                STATE["retries"] += 1
                if STATE["retries"] >= MAX_RETRIES:
                    return _fail_and_next(target_proj, f"Ошибка PATCH в {rel_path}")
                return note_sent({"action": "reply", "text": msg_p}, task)
            log(f"🩹 Патч применён [{target_proj.name}]: {rel_path}")
        elif cmd in ("CREATE", "REPLACE_ALL", "OVERWRITE", "APPEND", "UPDATE"):
            try:
                write_with_backup(target_proj, rel_path, body, append=(cmd == "APPEND"))
                ok_w, msg_w = True, "OK"
            except Exception as _e:
                ok_w, msg_w = False, str(_e)
            if not ok_w:
                log_error(f"Ошибка {cmd} в '{rel_path}': {msg_w}", project=target_proj.name, file=rel_path, also_print=True)
                STATE["retries"] += 1
                if STATE["retries"] >= MAX_RETRIES:
                    return _fail_and_next(target_proj, f"Ошибка {cmd} в {rel_path}")
                return note_sent({"action": "reply", "text": msg_w}, task)
            log(f"✅ Сохранён [{target_proj.name}]: {rel_path}")
        return None

    if is_core_edit:
        try:
            with core_safe_transaction(target_proj, [norm_rel]):
                early_err = _apply_file_mutation()
                if early_err is not None:
                    return early_err
        except CoreTransactionError as tx_err:
            log_error(f"Откат транзакции ядра ({rel_path}): {tx_err}", project=target_proj.name, file=rel_path, also_print=True)
            STATE["retries"] += 1
            if STATE["retries"] >= MAX_RETRIES:
                return _fail_and_next(target_proj, f"Транзакция ядра отклонена: {rel_path}")
            return note_sent({"action": "reply", "text": f"⚠️ {tx_err}"}, task)
    else:
        early_err = _apply_file_mutation()
        if early_err is not None:
            return early_err

    if rel_path.endswith(".py") and cmd != "DELETE":
        if rel_path not in STATE["modified_py_files"]:
            STATE["modified_py_files"].append(rel_path)
        if is_done:
            full_code = (target_proj / rel_path).read_text("utf-8", errors="ignore")
            ok_full, err_full = validate_code(rel_path, full_code, max_lines=9999, check_ast=True)
            if not ok_full:
                log_error(f"Ошибка AST в {rel_path}: {err_full}", project=target_proj.name, file=rel_path, also_print=True)
                STATE["retries"] += 1
                if STATE["retries"] >= MAX_RETRIES:
                    return _fail_and_next(target_proj, f"Ошибка AST в {rel_path}: {err_full}")
                return note_sent({"action": "reply", "text": f"⚠️ Итоговый файл {rel_path} содержит ошибку: {err_full}"}, task)
        try:
            sync_project_guide(target_proj)
        except Exception:
            pass

    try:
        t_doc = time.perf_counter()
        export_context_doc(target_proj)
        log_step("export_context_doc", project=target_proj.name, elapsed_ms=(time.perf_counter() - t_doc) * 1000, also_print=True)
    except Exception as exc:
        log_error(f"Ошибка export_context_doc: {exc}", project=target_proj.name, also_print=True)

    if is_done:
        py_files = list(dict.fromkeys(STATE.get("modified_py_files", [])))
        ok_test, test_err = _run_project_post_test(target_proj, py_files)
        if not ok_test:
            STATE["retries"] += 1
            if STATE["retries"] >= MAX_RETRIES:
                return _fail_and_next(target_proj, test_err.splitlines()[0])
            bt = chr(96) * 3
            return note_sent(
                {
                    "action": "reply",
                    "text": (
                        f"⚠️ DONE отклонён — пост-тест проекта {target_proj.name} упал:\n"
                        f"{bt}\n{test_err}\n{bt}\n"
                        f"Прочитай проблемный файл (через {_EQ3} READ: путь/файл [start, end] {_EQ3}), исправь ошибку через {_EQ3} PATCH: ... {_EQ3} и повтори {_DONE_TAG}."
                    ),
                },
                task,
            )
        try:
            t_git = time.perf_counter()
            ok_c, msg_c = auto_commit_verified(target_proj, task)
            if ok_c:
                log_step(f"auto_commit_verified: {msg_c}", project=target_proj.name, elapsed_ms=(time.perf_counter() - t_git) * 1000, also_print=True)
        except Exception as exc:
            log_error(f"Ошибка auto_commit_verified: {exc}", project=target_proj.name, also_print=True)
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

    elapsed_step = (time.perf_counter() - t_step_start) * 1000
    log_step(f"Шаг завершён: {cmd} {rel_path}", project=target_proj.name, elapsed_ms=elapsed_step, also_print=True)
    reply_step = f"✅ {cmd} {rel_path} выполнен. Продолжай задачу ({task}) или завершай с {_DONE_TAG}."
    STATE["last_prompt_text"] = reply_step
    return note_sent({"action": "reply", "text": reply_step}, task)
