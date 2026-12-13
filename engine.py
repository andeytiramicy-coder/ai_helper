from datetime import datetime
import importlib
from pathlib import Path
import re
import winsound
import file_ops
import git_export
from file_ops import (
    CODE_EXTS,
    apply_patch,
    detect_stack,
    export_context_doc,
    git_commit,
    init_git_repo,
    write_with_backup,
)
from git_export import git_push_repo_async
from nudge_guard import maybe_nudge, track_reply
from recovery_guard import check_stalled_or_broken, note_sent
from validator import check_unclosed_tags, clean_markdown, validate_code

HELPER_DIR = Path(__file__).parent
ACTIVE_FILE = HELPER_DIR / "active_project.txt"
PROJECTS_ROOT = Path(r"C:\Projects")
DEFAULT_PROJECT = PROJECTS_ROOT / "godot_souls"
CRASH_LOG = HELPER_DIR / "crash_log.txt"
MAX_LINES, MAX_RETRIES = 180, 3

BLOCK_RE = re.compile(
    r"===\s*(CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ):\s*([a-zA-Z0-9_./-]+\.[a-zA-Z0-9]+)\s*===\s*\n((?:(?!===\s*(?:CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ):).)*?)\n===\s*END\s*===",
    re.DOTALL,
)

PROCESSED = set()
LOGS: list[str] = []
STATE = {
    "current_task": None,
    "retries": 0,
    "last_proj": None,
    "last_file": None,
    "paused": False,
    "manager_req": None,
    "manager_ans": "",
}


def log(msg: str) -> None:
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    LOGS.append(line)
    if len(LOGS) > 120:
        LOGS.pop(0)
    with open(CRASH_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def get_project_dir() -> Path:
    if not ACTIVE_FILE.exists():
        ACTIVE_FILE.write_text(str(DEFAULT_PROJECT), encoding="utf-8")
    raw = ACTIVE_FILE.read_text("utf-8").strip()
    p = Path(raw) if raw else DEFAULT_PROJECT
    p.mkdir(parents=True, exist_ok=True)
    if STATE["last_proj"] != str(p):
        STATE["last_proj"] = str(p)
        STATE["current_task"], STATE["retries"] = None, 0
        if init_git_repo(p):
            log(f"📦 Git инициализирован в {p.name}")
        export_context_doc(p)
    return p


def normalize_task_key(line: str) -> str:
    s = re.sub(r"^\[(?:DONE|FAILED|SKIPPED)\]\s*", "", line.strip(), flags=re.IGNORECASE)
    s = re.sub(r"\s*\([^()]*\)\s*$", "", s)
    return re.sub(r"\s+", " ", s).lower()

def append_unique_tasks(tf: Path, raw_lines: list[str], max_batch: int = 8) -> int:
    existing_text = tf.read_text("utf-8") if tf.exists() else "# Очередь задач\n"
    seen = {
        normalize_task_key(l)
        for l in existing_text.splitlines()
        if l.strip() and not l.strip().startswith("#")
    }
    added: list[str] = []
    for raw in raw_lines:
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        key = normalize_task_key(s)
        if not key or key in seen:
            continue
        seen.add(key)
        added.append(s)
        if len(added) >= max_batch:
            break
    if added:
        prefix = existing_text if existing_text.endswith("\n") or not existing_text else existing_text + "\n"
        tf.write_text(prefix + "\n".join(added) + "\n", encoding="utf-8")
    return len(added)

def get_next_task(proj: Path) -> str | None:
    tf = proj / "tasks.txt"
    if not tf.exists():
        tf.write_text("# Очередь задач\n", encoding="utf-8")
        return None
    for line in tf.read_text("utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith(("[DONE]", "[FAILED]", "[SKIPPED]", "#")):
            return s
    return None


def mark_task(proj: Path, task: str, status: str, reason: str = "") -> None:
    targets = {proj / "tasks.txt", HELPER_DIR / "tasks.txt"}
    if STATE.get("task_proj"):
        targets.add(Path(STATE["task_proj"]) / "tasks.txt")
    if STATE.get("queue_proj"):
        targets.add(Path(STATE["queue_proj"]) / "tasks.txt")
    for tf in targets:
        if not tf.exists():
            continue
        lines = tf.read_text("utf-8").splitlines()
        changed = False
        for i, line in enumerate(lines):
            if line.strip() == task:
                lines[i] = f"[{status}] {task}" + (f" ({reason})" if reason else "")
                changed = True
        if changed:
            tf.write_text("\n".join(lines) + "\n", encoding="utf-8")
    STATE["current_task"], STATE["retries"] = None, 0


def _list_project_files(proj: Path) -> str:
    skip = {".git", ".venv", "venv", ".backups", "__pycache__", ".godot"}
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


def _find_global_next_task(current_proj: Path) -> tuple[Path, str] | None:
    nxt = get_next_task(current_proj)
    if nxt:
        return current_proj, nxt
    if not PROJECTS_ROOT.exists():
        return None
    skip = file_ops.IGNORE_PROJECTS | file_ops.SKIP_DIRS
    for d in sorted(PROJECTS_ROOT.iterdir(), key=lambda x: x.name.lower()):
        if not d.is_dir() or d.name.startswith(".") or d.name in skip or d == current_proj:
            continue
        t = get_next_task(d)
        if t:
            ACTIVE_FILE.write_text(str(d), encoding="utf-8")
            log(f"🌐 Автопереключение на очередь проекта: {d.name}")
            return d, t
    return None


def _resolve_target_project(default_proj: Path, task: str) -> Path | None:
    m_named = re.match(r"^\s*Проект\s*:\s*([a-zA-Z0-9_.-]+)", task, re.IGNORECASE)
    if m_named:
        wanted = m_named.group(1)
        target = PROJECTS_ROOT / wanted
        if not target.exists():
            return None
        if wanted != default_proj.name:
            log(f"🔀 Переключение на указанный проект: {wanted}")
        ACTIVE_FILE.write_text(str(target), encoding="utf-8")
        STATE["last_proj"] = str(target)
        return target
    return default_proj


def start_task_prompt(base_proj: Path, task: str) -> dict:
    proj = _resolve_target_project(base_proj, task)
    if proj is None:
        log(f"⏭️ Пропуск задачи (папка проекта не найдена в C:\\Projects): {task}")
        mark_task(base_proj, task, "SKIPPED", "папка не найдена")
        found = _find_global_next_task(base_proj)
        return start_task_prompt(*found) if found else {"action": "idle"}
    STATE["current_task"], STATE["retries"], STATE["task_proj"], STATE["queue_proj"] = task, 0, str(proj), str(base_proj)
    log(f"▶️ [{proj.name}] Старт: {task}")
    prompt = (
        f"ПРОЕКТ: {proj.name} | СТЕК: {detect_stack(proj)}\n"
        f"ФАЙЛЫ В ПРОЕКТЕ: {_list_project_files(proj)}\n"
        f"ЗАДАЧА: {task}\n"
        "ПРАВИЛА: Отвечай строго 1 командой в блоке ```python ... ``` (пути пиши относительно корня проекта, без имени папки проекта в начале!):\n"
        "=== READ: файл.ext ===\nпусто\n=== END ===\n"
        "=== CREATE: файл.ext ===\nкод\n=== END ===\n"
        "=== REPLACE_ALL: файл.ext ===\nполный новый код файла\n=== END ===\n"
        "=== APPEND: файл.ext ===\nпродолжение\n=== END ===\n"
        "=== PATCH: файл.ext ===\n<<< FIND\nстарое\n=== REPLACE\nновое\n>>> END\n=== END ===\n"
        "ОГРАНИЧЕНИЕ ДЛИНЫ: Максимум 380 строк за один ответ! Если файл длиннее 320 строк — разбей его на 2 модуля или запиши первые 180-220 строк через CREATE с === NEXT: дальше === в конце, а остаток допиши через APPEND. НИКОГДА не используй тройные обратные кавычки внутри самого кода!\n"
        "Совет: для правки существующего файла надёжнее сначала сделать READ, а затем REPLACE_ALL.\n"
        "В конце ответа ВНУТРИ блока ```python ... ``` после === END === обязательно ставь === NEXT: дальше === или === DONE ===."
    )
    return note_sent({"action": "reply", "text": prompt}, task)


def _fail_and_next(base_proj: Path, reason: str) -> dict:
    bad_t = STATE["current_task"]
    log(f"❌ Задача провалена ({reason}): {bad_t}")
    mark_task(base_proj, bad_t, "FAILED", reason)
    nxt = get_next_task(base_proj)
    return start_task_prompt(base_proj, nxt) if nxt else {"action": "idle"}


def handle_step(payload: dict) -> dict:
    try:
        importlib.reload(file_ops)
        importlib.reload(git_export)
    except Exception:
        pass
    base_proj = get_project_dir()
    proj = Path(STATE["task_proj"]) if STATE.get("task_proj") else base_proj
    source = (
        (payload.get("codeBlock") or "")
        .replace("\xa0", " ")
        .replace("\r\n", "\n")

    )

    if "=== MANAGER_REPLY ===" in source and "=== END ===" in source:
        m = re.search(
            r"===\s*MANAGER_REPLY\s*===\s*\n(.*?)\n===\s*END\s*===",
            source,
            re.DOTALL,
        )
        if m:
            STATE["manager_ans"] = m.group(1).strip()
            STATE["manager_req"] = None
            log("💬 ИИ-Менеджер подготовил ответ клиенту!")
            return {"action": "wait"}

    if STATE["manager_req"]:
        req = STATE["manager_req"]
        STATE["manager_req"] = None
        log("📨 Запрашиваю ответ у ИИ-Менеджера...")
        prompt = (
            f"Ты ИИ-менеджер IT-студии. Сообщение/ТЗ клиента:\n{req}\n\n"
            "Выдай строго в едином блоке ```python ... ```:\n"
            "=== MANAGER_REPLY ===\n"
            "1) ОТВЕТ КЛИЕНТУ:\n(вежливый, уверенный текст отклика без воды)\n\n"
            "2) 3 УТОЧНЯЮЩИХ ВОПРОСА:\n...\n\n"
            "3) ЗАДАЧИ ДЛЯ ОЧЕРЕДИ:\n(список коротких задач по 1 на строку)\n"
            "=== END ==="
        )
        return {"action": "reply", "text": prompt}

    if "ADD_TASKS:" in source and "END" in source:
        matches = list(re.finditer(
            r"={2,3}\s*ADD_TASKS:\s*([^\n=]+?)\s*={2,3}\s*(.*?)\s*={2,3}\s*END\s*={2,3}",
            source,
            re.DOTALL,
        ))

        if matches:
            added_total = 0
            last_target = base_proj
            for m_tasks in matches:
                target_name = re.sub(r"[^a-zA-Z0-9_.-]", "", m_tasks.group(1).strip())
                t_proj = (PROJECTS_ROOT / target_name) if target_name else base_proj
                t_proj.mkdir(parents=True, exist_ok=True)
                tf = t_proj / "tasks.txt"
                raw_lines = [l.strip() for l in m_tasks.group(2).splitlines() if l.strip()]
                added_cnt = append_unique_tasks(tf, raw_lines, max_batch=6)
                if added_cnt > 0:
                    export_context_doc(t_proj)
                    added_total += added_cnt
                    last_target = t_proj
                    log(f"📥 Авто-добавлено задач в {t_proj.name}: {added_cnt}")
            if added_total > 0:
                ACTIVE_FILE.write_text(str(last_target), encoding="utf-8")
                nxt = get_next_task(last_target)
                return start_task_prompt(last_target, nxt) if nxt else {"action": "wait"}
            return {"action": "wait"}
        if False:
            raw_lines = [l.strip() for l in m_tasks.group(2).splitlines() if l.strip()]
            sig_tasks = hash((str(base_proj), "ADD_TASKS", tuple(raw_lines)))
            if raw_lines and sig_tasks not in PROCESSED:
                PROCESSED.add(sig_tasks)
                STATE["paused"] = False
                tf = base_proj / "tasks.txt"
                prev = tf.read_text("utf-8").rstrip("\n") if tf.exists() else "# Очередь задач"
                tf.write_text(prev + "\n" + "\n".join(raw_lines) + "\n", encoding="utf-8")
                log(f"📥 Добавлено задач из чата (пауза снята): {len(raw_lines)}")
                if not STATE["current_task"]:
                    nxt = get_next_task(base_proj)
                    if nxt:
                        return start_task_prompt(base_proj, nxt)

    if STATE["paused"]:
        return {"action": "idle"}

    if not STATE["current_task"]:
        found = _find_global_next_task(base_proj)
        if found:
            return start_task_prompt(*found)
        if STATE.get("task_proj"):
            finished_proj = Path(STATE["task_proj"])
            STATE["task_proj"] = None
            git_push_repo_async(finished_proj, log)
            log("🎉 ВСЕ ЗАДАЧИ ВЫПОЛНЕНЫ! Готово.")
            try:
                winsound.MessageBeep()
            except Exception:
                pass
            return {
                "action": "reply",
                "text": "✅ Все задачи выполнены! (Не забудь проверить README.md и сдачу проекта).",
            }
        return {"action": "idle"}

    unclosed_err = check_unclosed_tags(source, STATE["current_task"])
    if unclosed_err:
        bad_sig = hash(("UNCLOSED", STATE["current_task"], len(source)))
        if bad_sig not in PROCESSED:
            PROCESSED.add(bad_sig)
            STATE["retries"] += 1
            log(f"?? ????? ???? ??????? ({STATE['retries']}/{MAX_RETRIES}) ? ?????????? ???????????/?????????")
            if STATE["retries"] >= MAX_RETRIES:
                return _fail_and_next(base_proj, "????? ????????? ?? === END ===")
            return note_sent({"action": "reply", "text": unclosed_err}, STATE["current_task"])

    matches = BLOCK_RE.findall(source)
    if not matches:
        if "=== DONE ===" in source:
            done_t = STATE["current_task"]
            log(f"🏁 Готово: {done_t}")
            mark_task(base_proj, done_t, "DONE")
            git_commit(proj, f"feat: {done_t}")
            found = _find_global_next_task(base_proj)
            if found:
                return start_task_prompt(*found)
            STATE["task_proj"] = None
            git_push_repo_async(proj, log)
            log("🎉 ВСЕ ЗАДАЧИ ВЫПОЛНЕНЫ! Готово.")
            try:
                winsound.MessageBeep()
            except Exception:
                pass
            return {
                "action": "reply",
                "text": "✅ Все задачи выполнены! (Не забудь проверить README.md и сдачу проекта).",
            }
        rec = check_stalled_or_broken(
            source, STATE, PROCESSED, MAX_RETRIES, log,
            lambda r: _fail_and_next(base_proj, r), is_duplicate=False,
        )
        return rec if rec else {"action": "wait"}

    act, rel, code = matches[-1]
    rel_clean = rel.strip()
    if rel_clean.startswith(f"{proj.name}/"):
        rel_clean = rel_clean[len(proj.name) + 1 :]

    sig = hash((str(proj), STATE["current_task"], act, rel_clean, code.strip()))
    if sig in PROCESSED:
        rec = check_stalled_or_broken(
            source, STATE, PROCESSED, MAX_RETRIES, log,
            lambda r: _fail_and_next(base_proj, r), is_duplicate=True,
        )
        return rec if rec else {"action": "wait"}
    PROCESSED.add(sig)

    tgt = proj / rel_clean
    if act == "READ":
        if not tgt.exists():
            return {
                "action": "reply",
                "text": (
                    f"Файл {rel_clean} не найден. Доступные файлы:"
                    f" {_list_project_files(proj)}"
                ),
            }
        log(f"📖 Читаю {rel_clean}...")
        return {
            "action": "reply",
            "text": (
                f"Содержимое {rel_clean}:\n```text\n{tgt.read_text('utf-8')}\n```\n"
                f"Теперь выполни задачу и обнови {rel_clean} через REPLACE_ALL или PATCH, в конце поставь === DONE ===."
            ),
        }

    if act == "DELETE" and tgt.exists():
        tgt.unlink()
        export_context_doc(proj)
        log(f"🗑️ Удален: {rel_clean}")
    elif act == "APPEND":
        tgt.parent.mkdir(parents=True, exist_ok=True)
        prev = tgt.read_text("utf-8") if tgt.exists() else ""
        tgt.write_text(
            prev.rstrip("\n") + "\n\n" + clean_markdown(code) + "\n",
            encoding="utf-8",
        )
        export_context_doc(proj)
        log(f"➕ Дописан: {rel_clean}")
    else:
        if act == "PATCH":
            ok_p, res_p = apply_patch(tgt, code)
            if not ok_p:
                STATE["retries"] += 1
                if STATE["retries"] >= MAX_RETRIES:
                    mark_task(
                        proj, STATE["current_task"], "FAILED", "ошибка PATCH"
                    )
                    return handle_step(payload)
                return {"action": "reply", "text": res_p}
            clean = res_p.strip()
        else:
            clean = clean_markdown(code)

        if "=== NEXT: дальше ===" not in source[source.rfind(code) :]:
            ok, err = validate_code(rel_clean, clean, MAX_LINES)
            if not ok:
                STATE["retries"] += 1
                log(
                    f"⚠️ Валидация ({STATE['retries']}/{MAX_RETRIES}): {err}"
                )
                if STATE["retries"] >= MAX_RETRIES:
                    mark_task(
                        base_proj,
                        STATE["current_task"],
                        "FAILED",
                        "ошибка валидации",
                    )
                    STATE["task_proj"] = None
                    return handle_step(payload)
                return {"action": "reply", "text": err}

        write_with_backup(proj, tgt, clean)
        log(
            f"{'♻️ Переписан' if act in ('REPLACE_ALL', 'OVERWRITE') else '✅ Сохранен'}:"
            f" {rel_clean}"
        )

    tail = source[source.rfind(code) :] if code else source
    if "=== NEXT: дальше ===" in tail:
        return {
            "action": "reply",
            "text": (
                "дальше (продолжай через APPEND! В конце === NEXT: дальше ==="
                " или === DONE ===)"
            ),
        }
    if "=== DONE ===" in tail:
        done_t = STATE["current_task"]
        log(f"🏁 Готово: {done_t}")
        mark_task(base_proj, done_t, "DONE")
        git_commit(proj, f"feat: {done_t}")
        git_push_repo_async(proj, log)
        found = _find_global_next_task(base_proj)
        if found:
            return start_task_prompt(*found)
        STATE["task_proj"] = None
        log("🎉 ВСЕ ЗАДАЧИ ВЫПОЛНЕНЫ! Готово.")
        try:
            winsound.MessageBeep()
        except Exception:
            pass
        return {
            "action": "reply",
            "text": "✅ Все задачи выполнены!",
        }
    return {"action": "wait"}
