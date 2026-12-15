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
from recovery_guard import check_stalled_or_broken, note_sent
from task_queue import append_unique_tasks, find_global_next_task, get_next_task, mark_task_in_files, normalize_task_key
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


def mark_task(proj: Path, task: str, status: str, reason: str = "") -> None:
    mark_task_in_files(proj, STATE, task, status, reason)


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
    return find_global_next_task(current_proj, file_ops.IGNORE_PROJECTS | file_ops.SKIP_DIRS, log)


def _resolve_target_project(default_proj: Path, task: str) -> Path | None:
    m_named = re.match(r"^\s*(?:Проект|РџСЂРѕРµРєС‚)\s*:\s*([a-zA-Z0-9_.-]+)", task, re.IGNORECASE)
    if not m_named:
        m_named = re.search(r"(?:Проект|РџСЂРѕРµРєС‚)\s*:\s*([a-zA-Z0-9_.-]+)", task, re.IGNORECASE)
    if m_named:
        wanted = m_named.group(1)
        target = PROJECTS_ROOT / wanted
        target.mkdir(parents=True, exist_ok=True)
        if wanted != default_proj.name:
            log(f"🔀 Переключение на указанный проект: {wanted}")
        ACTIVE_FILE.write_text(str(target), encoding="utf-8")
        STATE["last_proj"] = str(target)
        return target
    return default_proj
