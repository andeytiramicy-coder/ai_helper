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
