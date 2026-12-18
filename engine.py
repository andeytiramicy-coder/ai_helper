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
            log(f"СЂСџвЂњВ¦ Git Р С‘Р Р…Р С‘РЎвЂ Р С‘Р В°Р В»Р С‘Р В·Р С‘РЎР‚Р С•Р Р†Р В°Р Р… Р Р† {p.name}")
        export_context_doc(p)
    return p


def normalize_task_key(line: str) -> str:
    s = re.sub(r"^\[(?:DONE|FAILED|SKIPPED)\]\s*", "", line.strip(), flags=re.IGNORECASE)
    s = re.sub(r"\s*\([^()]*\)\s*$", "", s)
    return re.sub(r"\s+", " ", s).lower()

def append_unique_tasks(tf: Path, raw_lines: list[str], max_batch: int = 8) -> int:
    existing_text = tf.read_text("utf-8") if tf.exists() else "# Р С›РЎвЂЎР ВµРЎР‚Р ВµР Т‘РЎРЉ Р В·Р В°Р Т‘Р В°РЎвЂЎ\n"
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
        tf.write_text("# Р С›РЎвЂЎР ВµРЎР‚Р ВµР Т‘РЎРЉ Р В·Р В°Р Т‘Р В°РЎвЂЎ\n", encoding="utf-8")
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
    return ", ".join(files[:40]) or "Р С—Р С•Р С”Р В° Р С—РЎС“РЎРѓРЎвЂљР С•"


def _get_projects_tree() -> str:
    if not PROJECTS_ROOT.exists():
        return "Р С—РЎС“РЎРѓРЎвЂљР С•"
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
            lines.append(f"- {d.name}/ ({len(files)} РЎвЂћР В°Р в„–Р В»Р С•Р Р†): {preview}")
    return "\n".join(lines) or "Р С—РЎС“РЎРѓРЎвЂљР С•"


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
            log(f"СЂСџРЉС’ Р С’Р Р†РЎвЂљР С•Р С—Р ВµРЎР‚Р ВµР С”Р В»РЎР‹РЎвЂЎР ВµР Р…Р С‘Р Вµ Р Р…Р В° Р С•РЎвЂЎР ВµРЎР‚Р ВµР Т‘РЎРЉ Р С—РЎР‚Р С•Р ВµР С”РЎвЂљР В°: {d.name}")
            return d, t
    return None


def _resolve_target_project(default_proj: Path, task: str) -> Path | None:
    m_named = re.match(r"^\s*Р СџРЎР‚Р С•Р ВµР С”РЎвЂљ\s*:\s*([a-zA-Z0-9_.-]+)", task, re.IGNORECASE)
    if m_named:
        wanted = m_named.group(1)
        target = PROJECTS_ROOT / wanted
        target.mkdir(parents=True, exist_ok=True)
        if wanted != default_proj.name:
            log(f"СЂСџвЂќР‚ Р СџР ВµРЎР‚Р ВµР С”Р В»РЎР‹РЎвЂЎР ВµР Р…Р С‘Р Вµ Р Р…Р В° РЎС“Р С”Р В°Р В·Р В°Р Р…Р Р…РЎвЂ№Р в„– Р С—РЎР‚Р С•Р ВµР С”РЎвЂљ: {wanted}")
        ACTIVE_FILE.write_text(str(target), encoding="utf-8")
        STATE["last_proj"] = str(target)
        return target
    return default_proj


def start_task_prompt(base_proj: Path, task: str) -> dict:
    proj = _resolve_target_project(base_proj, task)
    if proj is None:
        log(f"РІРЏВ­РїС‘РЏ Р СџРЎР‚Р С•Р С—РЎС“РЎРѓР С” Р В·Р В°Р Т‘Р В°РЎвЂЎР С‘ (Р С—Р В°Р С—Р С”Р В° Р С—РЎР‚Р С•Р ВµР С”РЎвЂљР В° Р Р…Р Вµ Р Р…Р В°Р в„–Р Т‘Р ВµР Р…Р В° Р Р† C:\\Projects): {task}")
        mark_task_in_files(base_proj, STATE, task, "SKIPPED", "Р С—Р В°Р С—Р С”Р В° Р Р…Р Вµ Р Р…Р В°Р в„–Р Т‘Р ВµР Р…Р В°")
        found = _find_global_next_task(base_proj)
        return start_task_prompt(*found) if found else {"action": "idle"}
    STATE["current_task"], STATE["retries"], STATE["task_proj"], STATE["queue_proj"] = task, 0, str(proj), str(base_proj)
    log(f"РІвЂ“В¶РїС‘РЏ [{proj.name}] Р РЋРЎвЂљР В°РЎР‚РЎвЂљ: {task}")
    prompt = (
        f"Р СџР В Р С›Р вЂўР С™Р Сћ: {proj.name} | Р РЋР СћР вЂўР С™: {detect_stack(proj)}\n"
        f"Р В¤Р С’Р в„ўР вЂєР В« Р вЂ™ Р СџР В Р С›Р вЂўР С™Р СћР вЂў: {_list_project_files(proj)}\n"
        f"Р вЂ”Р С’Р вЂќР С’Р В§Р С’: {task}\n"
        "Р СџР В Р С’Р вЂ™Р ВР вЂєР С’: Р С›РЎвЂљР Р†Р ВµРЎвЂЎР В°Р в„– РЎРѓРЎвЂљРЎР‚Р С•Р С–Р С• 1 Р С”Р С•Р СР В°Р Р…Р Т‘Р С•Р в„– Р Р† Р В±Р В»Р С•Р С”Р Вµ ```python ... ``` (Р С—РЎС“РЎвЂљР С‘ Р С—Р С‘РЎв‚¬Р С‘ Р С•РЎвЂљР Р…Р С•РЎРѓР С‘РЎвЂљР ВµР В»РЎРЉР Р…Р С• Р С”Р С•РЎР‚Р Р…РЎРЏ Р С—РЎР‚Р С•Р ВµР С”РЎвЂљР В°, Р В±Р ВµР В· Р С‘Р СР ВµР Р…Р С‘ Р С—Р В°Р С—Р С”Р С‘ Р С—РЎР‚Р С•Р ВµР С”РЎвЂљР В° Р Р† Р Р…Р В°РЎвЂЎР В°Р В»Р Вµ!):\n"
        "=== READ: РЎвЂћР В°Р в„–Р В».ext ===\nР С—РЎС“РЎРѓРЎвЂљР С•\n=== END ===\n"
        "=== CREATE: РЎвЂћР В°Р в„–Р В».ext ===\nР С”Р С•Р Т‘\n=== END ===\n"
        "=== REPLACE_ALL: РЎвЂћР В°Р в„–Р В».ext ===\nР С—Р С•Р В»Р Р…РЎвЂ№Р в„– Р Р…Р С•Р Р†РЎвЂ№Р в„– Р С”Р С•Р Т‘ РЎвЂћР В°Р в„–Р В»Р В°\n=== END ===\n"
        "=== APPEND: РЎвЂћР В°Р в„–Р В».ext ===\nР С—РЎР‚Р С•Р Т‘Р С•Р В»Р В¶Р ВµР Р…Р С‘Р Вµ\n=== END ===\n"
        "=== PATCH: РЎвЂћР В°Р в„–Р В».ext ===\n<<< FIND\nРЎРѓРЎвЂљР В°РЎР‚Р С•Р Вµ\n=== REPLACE\nР Р…Р С•Р Р†Р С•Р Вµ\n>>> END\n=== END ===\n"
        "Р С›Р вЂњР В Р С’Р СњР ВР В§Р вЂўР СњР ВР вЂў Р вЂќР вЂєР ВР СњР В«: Р СљР В°Р С”РЎРѓР С‘Р СРЎС“Р С 380 РЎРѓРЎвЂљРЎР‚Р С•Р С” Р В·Р В° Р С•Р Т‘Р С‘Р Р… Р С•РЎвЂљР Р†Р ВµРЎвЂљ! Р вЂўРЎРѓР В»Р С‘ РЎвЂћР В°Р в„–Р В» Р Т‘Р В»Р С‘Р Р…Р Р…Р ВµР Вµ 320 РЎРѓРЎвЂљРЎР‚Р С•Р С” РІР‚вЂќ РЎР‚Р В°Р В·Р В±Р ВµР в„– Р ВµР С–Р С• Р Р…Р В° 2 Р СР С•Р Т‘РЎС“Р В»РЎРЏ Р С‘Р В»Р С‘ Р В·Р В°Р С—Р С‘РЎв‚¬Р С‘ Р С—Р ВµРЎР‚Р Р†РЎвЂ№Р Вµ 180-220 РЎРѓРЎвЂљРЎР‚Р С•Р С” РЎвЂЎР ВµРЎР‚Р ВµР В· CREATE РЎРѓ === NEXT: Р Т‘Р В°Р В»РЎРЉРЎв‚¬Р Вµ === Р Р† Р С”Р С•Р Р…РЎвЂ Р Вµ, Р В° Р С•РЎРѓРЎвЂљР В°РЎвЂљР С•Р С” Р Т‘Р С•Р С—Р С‘РЎв‚¬Р С‘ РЎвЂЎР ВµРЎР‚Р ВµР В· APPEND. Р СњР ВР С™Р С›Р вЂњР вЂќР С’ Р Р…Р Вµ Р С‘РЎРѓР С—Р С•Р В»РЎРЉР В·РЎС“Р в„– РЎвЂљРЎР‚Р С•Р в„–Р Р…РЎвЂ№Р Вµ Р С•Р В±РЎР‚Р В°РЎвЂљР Р…РЎвЂ№Р Вµ Р С”Р В°Р Р†РЎвЂ№РЎвЂЎР С”Р С‘ Р Р†Р Р…РЎС“РЎвЂљРЎР‚Р С‘ РЎРѓР В°Р СР С•Р С–Р С• Р С”Р С•Р Т‘Р В°!\n"
        "Р РЋР С•Р Р†Р ВµРЎвЂљ: Р Т‘Р В»РЎРЏ Р С—РЎР‚Р В°Р Р†Р С”Р С‘ РЎРѓРЎС“РЎвЂ°Р ВµРЎРѓРЎвЂљР Р†РЎС“РЎР‹РЎвЂ°Р ВµР С–Р С• РЎвЂћР В°Р в„–Р В»Р В° Р Р…Р В°Р Т‘РЎвЂР В¶Р Р…Р ВµР Вµ РЎРѓР Р…Р В°РЎвЂЎР В°Р В»Р В° РЎРѓР Т‘Р ВµР В»Р В°РЎвЂљРЎРЉ READ, Р В° Р В·Р В°РЎвЂљР ВµР С REPLACE_ALL.\n"
        "Р вЂ™ Р С”Р С•Р Р…РЎвЂ Р Вµ Р С•РЎвЂљР Р†Р ВµРЎвЂљР В° Р вЂ™Р СњР Р€Р СћР В Р В Р В±Р В»Р С•Р С”Р В° ```python ... ``` Р С—Р С•РЎРѓР В»Р Вµ === END === Р С•Р В±РЎРЏР В·Р В°РЎвЂљР ВµР В»РЎРЉР Р…Р С• РЎРѓРЎвЂљР В°Р Р†РЎРЉ === NEXT: Р Т‘Р В°Р В»РЎРЉРЎв‚¬Р Вµ === Р С‘Р В»Р С‘ === DONE ===."
    )
    return note_sent({"action": "reply", "text": prompt}, task)


def _fail_and_next(base_proj: Path, reason: str) -> dict:
    bad_t = STATE["current_task"]
    log(f"РІСњРЉ Р вЂ”Р В°Р Т‘Р В°РЎвЂЎР В° Р С—РЎР‚Р С•Р Р†Р В°Р В»Р ВµР Р…Р В° ({reason}): {bad_t}")
    mark_task_in_files(base_proj, STATE, bad_t, "FAILED", reason)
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
            log("СЂСџвЂ™В¬ Р ВР В-Р СљР ВµР Р…Р ВµР Т‘Р В¶Р ВµРЎР‚ Р С—Р С•Р Т‘Р С–Р С•РЎвЂљР С•Р Р†Р С‘Р В» Р С•РЎвЂљР Р†Р ВµРЎвЂљ Р С”Р В»Р С‘Р ВµР Р…РЎвЂљРЎС“!")
            return {"action": "wait"}

    if STATE["manager_req"]:
        req = STATE["manager_req"]
        STATE["manager_req"] = None
        log("СЂСџвЂњРЃ Р вЂ”Р В°Р С—РЎР‚Р В°РЎв‚¬Р С‘Р Р†Р В°РЎР‹ Р С•РЎвЂљР Р†Р ВµРЎвЂљ РЎС“ Р ВР В-Р СљР ВµР Р…Р ВµР Т‘Р В¶Р ВµРЎР‚Р В°...")
        prompt = (
            f"Р СћРЎвЂ№ Р ВР В-Р СР ВµР Р…Р ВµР Т‘Р В¶Р ВµРЎР‚ IT-РЎРѓРЎвЂљРЎС“Р Т‘Р С‘Р С‘. Р РЋР С•Р С•Р В±РЎвЂ°Р ВµР Р…Р С‘Р Вµ/Р СћР вЂ” Р С”Р В»Р С‘Р ВµР Р…РЎвЂљР В°:\n{req}\n\n"
            "Р вЂ™РЎвЂ№Р Т‘Р В°Р в„– РЎРѓРЎвЂљРЎР‚Р С•Р С–Р С• Р Р† Р ВµР Т‘Р С‘Р Р…Р С•Р С Р В±Р В»Р С•Р С”Р Вµ ```python ... ```:\n"
            "=== MANAGER_REPLY ===\n"
            "1) Р С›Р СћР вЂ™Р вЂўР Сћ Р С™Р вЂєР ВР вЂўР СњР СћР Р€:\n(Р Р†Р ВµР В¶Р В»Р С‘Р Р†РЎвЂ№Р в„–, РЎС“Р Р†Р ВµРЎР‚Р ВµР Р…Р Р…РЎвЂ№Р в„– РЎвЂљР ВµР С”РЎРѓРЎвЂљ Р С•РЎвЂљР С”Р В»Р С‘Р С”Р В° Р В±Р ВµР В· Р Р†Р С•Р Т‘РЎвЂ№)\n\n"
            "2) 3 Р Р€Р СћР С›Р В§Р СњР Р‡Р В®Р В©Р ВР Тђ Р вЂ™Р С›Р СџР В Р С›Р РЋР С’:\n...\n\n"
            "3) Р вЂ”Р С’Р вЂќР С’Р В§Р В Р вЂќР вЂєР Р‡ Р С›Р В§Р вЂўР В Р вЂўР вЂќР В:\n(РЎРѓР С—Р С‘РЎРѓР С•Р С” Р С”Р С•РЎР‚Р С•РЎвЂљР С”Р С‘РЎвЂ¦ Р В·Р В°Р Т‘Р В°РЎвЂЎ Р С—Р С• 1 Р Р…Р В° РЎРѓРЎвЂљРЎР‚Р С•Р С”РЎС“)\n"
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
                    log(f"СЂСџвЂњТђ Р С’Р Р†РЎвЂљР С•-Р Т‘Р С•Р В±Р В°Р Р†Р В»Р ВµР Р…Р С• Р В·Р В°Р Т‘Р В°РЎвЂЎ Р Р† {t_proj.name}: {added_cnt}")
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
                prev = tf.read_text("utf-8").rstrip("\n") if tf.exists() else "# Р С›РЎвЂЎР ВµРЎР‚Р ВµР Т‘РЎРЉ Р В·Р В°Р Т‘Р В°РЎвЂЎ"
                tf.write_text(prev + "\n" + "\n".join(raw_lines) + "\n", encoding="utf-8")
                log(f"СЂСџвЂњТђ Р вЂќР С•Р В±Р В°Р Р†Р В»Р ВµР Р…Р С• Р В·Р В°Р Т‘Р В°РЎвЂЎ Р С‘Р В· РЎвЂЎР В°РЎвЂљР В° (Р С—Р В°РЎС“Р В·Р В° РЎРѓР Р…РЎРЏРЎвЂљР В°): {len(raw_lines)}")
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
            log("СЂСџР‹вЂ° Р вЂ™Р РЋР вЂў Р вЂ”Р С’Р вЂќР С’Р В§Р В Р вЂ™Р В«Р СџР С›Р вЂєР СњР вЂўР СњР В«! Р вЂњР С•РЎвЂљР С•Р Р†Р С•.")
            try:
                winsound.MessageBeep()
            except Exception:
                pass
            return {
                "action": "reply",
                "text": "РІСљвЂ¦ Р вЂ™РЎРѓР Вµ Р В·Р В°Р Т‘Р В°РЎвЂЎР С‘ Р Р†РЎвЂ№Р С—Р С•Р В»Р Р…Р ВµР Р…РЎвЂ№! (Р СњР Вµ Р В·Р В°Р В±РЎС“Р Т‘РЎРЉ Р С—РЎР‚Р С•Р Р†Р ВµРЎР‚Р С‘РЎвЂљРЎРЉ README.md Р С‘ РЎРѓР Т‘Р В°РЎвЂЎРЎС“ Р С—РЎР‚Р С•Р ВµР С”РЎвЂљР В°).",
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
            log(f"СЂСџРЏРѓ Р вЂњР С•РЎвЂљР С•Р Р†Р С•: {done_t}")
            mark_task_in_files(base_proj, STATE, done_t, "DONE")
            git_commit(proj, f"feat: {done_t}")
            found = _find_global_next_task(base_proj)
            if found:
                return start_task_prompt(*found)
            STATE["task_proj"] = None
            git_push_repo_async(proj, log)
            log("СЂСџР‹вЂ° Р вЂ™Р РЋР вЂў Р вЂ”Р С’Р вЂќР С’Р В§Р В Р вЂ™Р В«Р СџР С›Р вЂєР СњР вЂўР СњР В«! Р вЂњР С•РЎвЂљР С•Р Р†Р С•.")
            try:
                winsound.MessageBeep()
            except Exception:
                pass
            return {
                "action": "reply",
                "text": "РІСљвЂ¦ Р вЂ™РЎРѓР Вµ Р В·Р В°Р Т‘Р В°РЎвЂЎР С‘ Р Р†РЎвЂ№Р С—Р С•Р В»Р Р…Р ВµР Р…РЎвЂ№! (Р СњР Вµ Р В·Р В°Р В±РЎС“Р Т‘РЎРЉ Р С—РЎР‚Р С•Р Р†Р ВµРЎР‚Р С‘РЎвЂљРЎРЉ README.md Р С‘ РЎРѓР Т‘Р В°РЎвЂЎРЎС“ Р С—РЎР‚Р С•Р ВµР С”РЎвЂљР В°).",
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
                    f"Р В¤Р В°Р в„–Р В» {rel_clean} Р Р…Р Вµ Р Р…Р В°Р в„–Р Т‘Р ВµР Р…. Р вЂќР С•РЎРѓРЎвЂљРЎС“Р С—Р Р…РЎвЂ№Р Вµ РЎвЂћР В°Р в„–Р В»РЎвЂ№:"
                    f" {_list_project_files(proj)}"
                ),
            }
        log(f"СЂСџвЂњвЂ“ Р В§Р С‘РЎвЂљР В°РЎР‹ {rel_clean}...")
        return {
            "action": "reply",
            "text": (
                f"Р РЋР С•Р Т‘Р ВµРЎР‚Р В¶Р С‘Р СР С•Р Вµ {rel_clean}:\n```text\n{tgt.read_text('utf-8')}\n```\n"
                f"Р СћР ВµР С—Р ВµРЎР‚РЎРЉ Р Р†РЎвЂ№Р С—Р С•Р В»Р Р…Р С‘ Р В·Р В°Р Т‘Р В°РЎвЂЎРЎС“ Р С‘ Р С•Р В±Р Р…Р С•Р Р†Р С‘ {rel_clean} РЎвЂЎР ВµРЎР‚Р ВµР В· REPLACE_ALL Р С‘Р В»Р С‘ PATCH, Р Р† Р С”Р С•Р Р…РЎвЂ Р Вµ Р С—Р С•РЎРѓРЎвЂљР В°Р Р†РЎРЉ === DONE ===."
            ),
        }

    if act == "DELETE" and tgt.exists():
        tgt.unlink()
        export_context_doc(proj)
        log(f"СЂСџвЂ”вЂРїС‘РЏ Р Р€Р Т‘Р В°Р В»Р ВµР Р…: {rel_clean}")
    elif act == "APPEND":
        tgt.parent.mkdir(parents=True, exist_ok=True)
        prev = tgt.read_text("utf-8") if tgt.exists() else ""
        tgt.write_text(
            prev.rstrip("\n") + "\n\n" + clean_markdown(code) + "\n",
            encoding="utf-8",
        )
        export_context_doc(proj)
        log(f"РІС›вЂў Р вЂќР С•Р С—Р С‘РЎРѓР В°Р Р…: {rel_clean}")
    else:
        if act == "PATCH":
            ok_p, res_p = apply_patch(tgt, code)
            if not ok_p:
                STATE["retries"] += 1
                if STATE["retries"] >= MAX_RETRIES:
                    mark_task_in_files(proj, STATE, STATE["current_task"], "FAILED", "Р С•РЎв‚¬Р С‘Р В±Р С”Р В° PATCH"
                    )
                    return handle_step(payload)
                return {"action": "reply", "text": res_p}
            clean = res_p.strip()
        else:
            clean = clean_markdown(code)

        if "=== NEXT: Р Т‘Р В°Р В»РЎРЉРЎв‚¬Р Вµ ===" not in source[source.rfind(code) :]:
            ok, err = validate_code(rel_clean, clean, MAX_LINES)
            if not ok:
                STATE["retries"] += 1
                log(
                    f"РІС™В РїС‘РЏ Р вЂ™Р В°Р В»Р С‘Р Т‘Р В°РЎвЂ Р С‘РЎРЏ ({STATE['retries']}/{MAX_RETRIES}): {err}"
                )
                if STATE["retries"] >= MAX_RETRIES:
                    mark_task_in_files(base_proj, STATE,
                        STATE["current_task"],
                        "FAILED",
                        "Р С•РЎв‚¬Р С‘Р В±Р С”Р В° Р Р†Р В°Р В»Р С‘Р Т‘Р В°РЎвЂ Р С‘Р С‘",
                    )
                    STATE["task_proj"] = None
                    return handle_step(payload)
                return {"action": "reply", "text": err}

        write_with_backup(proj, tgt, clean)
        log(
            f"{'РІв„ўВ»РїС‘РЏ Р СџР ВµРЎР‚Р ВµР С—Р С‘РЎРѓР В°Р Р…' if act in ('REPLACE_ALL', 'OVERWRITE') else 'РІСљвЂ¦ Р РЋР С•РЎвЂ¦РЎР‚Р В°Р Р…Р ВµР Р…'}:"
            f" {rel_clean}"
        )

    tail = source[source.rfind(code) :] if code else source
    if "=== NEXT: Р Т‘Р В°Р В»РЎРЉРЎв‚¬Р Вµ ===" in tail:
        return {
            "action": "reply",
            "text": (
                "Р Т‘Р В°Р В»РЎРЉРЎв‚¬Р Вµ (Р С—РЎР‚Р С•Р Т‘Р С•Р В»Р В¶Р В°Р в„– РЎвЂЎР ВµРЎР‚Р ВµР В· APPEND! Р вЂ™ Р С”Р С•Р Р…РЎвЂ Р Вµ === NEXT: Р Т‘Р В°Р В»РЎРЉРЎв‚¬Р Вµ ==="
                " Р С‘Р В»Р С‘ === DONE ===)"
            ),
        }
    if "=== DONE ===" in tail:
        done_t = STATE["current_task"]
        log(f"СЂСџРЏРѓ Р вЂњР С•РЎвЂљР С•Р Р†Р С•: {done_t}")
        mark_task_in_files(base_proj, STATE, done_t, "DONE")
        git_commit(proj, f"feat: {done_t}")
        git_push_repo_async(proj, log)
        found = _find_global_next_task(base_proj)
        if found:
            return start_task_prompt(*found)
        STATE["task_proj"] = None
        log("СЂСџР‹вЂ° Р вЂ™Р РЋР вЂў Р вЂ”Р С’Р вЂќР С’Р В§Р В Р вЂ™Р В«Р СџР С›Р вЂєР СњР вЂўР СњР В«! Р вЂњР С•РЎвЂљР С•Р Р†Р С•.")
        try:
            winsound.MessageBeep()
        except Exception:
            pass
        return {
            "action": "reply",
            "text": "РІСљвЂ¦ Р вЂ™РЎРѓР Вµ Р В·Р В°Р Т‘Р В°РЎвЂЎР С‘ Р Р†РЎвЂ№Р С—Р С•Р В»Р Р…Р ВµР Р…РЎвЂ№!",
        }
    return {"action": "wait"}

def handle_step(payload: dict) -> dict:
    try:
        importlib.reload(file_ops)
        importlib.reload(git_export)
    except Exception:
        pass
    base_proj = get_project_dir()
    cur_t = STATE.get("current_task") or ""
    proj = _resolve_target_project(base_proj, cur_t) if cur_t else (Path(STATE["task_proj"]) if STATE.get("task_proj") else base_proj)
    if cur_t:
        STATE["task_proj"] = str(proj)

    source = (
        (payload.get("codeBlock") or "")
        .replace("\xa0", " ")
        .replace("\r\n", "\n")
    )

    if "=== MANAGER_REPLY ===" in source and "=== END ===" in source:
        m = re.search(r"===\s*MANAGER_REPLY\s*===\s*\n(.*?)\n===\s*END\s*===", source, re.DOTALL)
        if m:
            STATE["manager_ans"] = m.group(1).strip()
            STATE["manager_req"] = None
            log("рџ’¬ РР-РњРµРЅРµРґР¶РµСЂ РїРѕРґРіРѕС‚РѕРІРёР» РѕС‚РІРµС‚ РєР»РёРµРЅС‚Сѓ!")
            return {"action": "wait"}

    if STATE["manager_req"]:
        req = STATE["manager_req"]
        STATE["manager_req"] = None
        log("рџ“Ё Р—Р°РїСЂР°С€РёРІР°СЋ РѕС‚РІРµС‚ Сѓ РР-РњРµРЅРµРґР¶РµСЂР°...")
        prompt = (
            f"РўС‹ РР-РјРµРЅРµРґР¶РµСЂ IT-СЃС‚СѓРґРёРё. РЎРѕРѕР±С‰РµРЅРёРµ/РўР— РєР»РёРµРЅС‚Р°:\n{req}\n\n"
            "Р’С‹РґР°Р№ СЃС‚СЂРѕРіРѕ РІ РµРґРёРЅРѕРј Р±Р»РѕРєРµ ```python ... ```:\n"
            "=== MANAGER_REPLY ===\n"
            "1) РћРўР’Р•Рў РљР›РР•РќРўРЈ:\n(РІРµР¶Р»РёРІС‹Р№, СѓРІРµСЂРµРЅРЅС‹Р№ С‚РµРєСЃС‚ РѕС‚РєР»РёРєР° Р±РµР· РІРѕРґС‹)\n\n"
            "2) 3 РЈРўРћР§РќРЇР®Р©РРҐ Р’РћРџР РћРЎРђ:\n...\n\n"
            "3) Р—РђР”РђР§Р Р”Р›РЇ РћР§Р•Р Р•Р”Р:\n(СЃРїРёСЃРѕРє РєРѕСЂРѕС‚РєРёС… Р·Р°РґР°С‡ РїРѕ 1 РЅР° СЃС‚СЂРѕРєСѓ)\n"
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
                    log(f"рџ“Ґ РђРІС‚Рѕ-РґРѕР±Р°РІР»РµРЅРѕ Р·Р°РґР°С‡ РІ {t_proj.name}: {added_cnt}")
            if added_total > 0:
                ACTIVE_FILE.write_text(str(last_target), encoding="utf-8")
                nxt = get_next_task(last_target)
                return start_task_prompt(last_target, nxt) if nxt else {"action": "wait"}
            return {"action": "wait"}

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
            log("рџЋ‰ Р’РЎР• Р—РђР”РђР§Р Р’Р«РџРћР›РќР•РќР«! Р“РѕС‚РѕРІРѕ.")
            try:
                winsound.MessageBeep()
            except Exception:
                pass
            return {
                "action": "reply",
                "text": "вњ… Р’СЃРµ Р·Р°РґР°С‡Рё РІС‹РїРѕР»РЅРµРЅС‹! (РќРµ Р·Р°Р±СѓРґСЊ РїСЂРѕРІРµСЂРёС‚СЊ README.md Рё СЃРґР°С‡Сѓ РїСЂРѕРµРєС‚Р°).",
            }
        return {"action": "idle"}

    unclosed_err = check_unclosed_tags(source, STATE["current_task"])
    if unclosed_err:
        bad_sig = hash(("UNCLOSED", STATE["current_task"], len(source)))
        if bad_sig not in PROCESSED:
            PROCESSED.add(bad_sig)
            STATE["retries"] += 1
            log(f"вљ пёЏ РћР±СЂС‹РІ С‚РµРіР° РєРѕРјР°РЅРґС‹ ({STATE['retries']}/{MAX_RETRIES}) вЂ” Р·Р°РїСЂР°С€РёРІР°СЋ РїСЂРѕРґРѕР»Р¶РµРЅРёРµ/СЂР°Р·Р±РёРµРЅРёРµ")
            if STATE["retries"] >= MAX_RETRIES:
                return _fail_and_next(base_proj, "РѕС‚РІРµС‚ РѕР±СЂРµР·Р°Р»СЃСЏ РґРѕ === END ===")
            return note_sent({"action": "reply", "text": unclosed_err}, STATE["current_task"])

    matches = BLOCK_RE.findall(source)
    if not matches:
        if "=== DONE ===" in source:
            done_t = STATE["current_task"]
            log(f"рџЏЃ Р“РѕС‚РѕРІРѕ: {done_t}")
            mark_task_in_files(base_proj, STATE, done_t, "DONE")
            git_commit(proj, f"feat: {done_t}")
            found = _find_global_next_task(base_proj)
            if found:
                return start_task_prompt(*found)
            STATE["task_proj"] = None
            git_push_repo_async(proj, log)
            log("рџЋ‰ Р’РЎР• Р—РђР”РђР§Р Р’Р«РџРћР›РќР•РќР«! Р“РѕС‚РѕРІРѕ.")
            try:
                winsound.MessageBeep()
            except Exception:
                pass
            return {
                "action": "reply",
                "text": "вњ… Р’СЃРµ Р·Р°РґР°С‡Рё РІС‹РїРѕР»РЅРµРЅС‹! (РќРµ Р·Р°Р±СѓРґСЊ РїСЂРѕРІРµСЂРёС‚СЊ README.md Рё СЃРґР°С‡Сѓ РїСЂРѕРµРєС‚Р°).",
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
            return {"action": "reply", "text": f"Р¤Р°Р№Р» {rel_clean} РЅРµ РЅР°Р№РґРµРЅ. Р”РѕСЃС‚СѓРїРЅС‹Рµ С„Р°Р№Р»С‹: {_list_project_files(proj)}"}
        log(f"рџ“– Р§РёС‚Р°СЋ {rel_clean}...")
        return {
            "action": "reply",
            "text": (
                f"РЎРѕРґРµСЂР¶РёРјРѕРµ {rel_clean}:\n```text\n{tgt.read_text('utf-8')}\n```\n"
                f"РўРµРїРµСЂСЊ РІС‹РїРѕР»РЅРё Р·Р°РґР°С‡Сѓ Рё РѕР±РЅРѕРІРё {rel_clean} С‡РµСЂРµР· REPLACE_ALL РёР»Рё PATCH, РІ РєРѕРЅС†Рµ РїРѕСЃС‚Р°РІСЊ === DONE ===."
            ),
        }

    if act == "DELETE" and tgt.exists():
        tgt.unlink()
        export_context_doc(proj)
        log(f"рџ—‘пёЏ РЈРґР°Р»С‘РЅ: {rel_clean}")
    elif act == "APPEND":
        prev = tgt.read_text("utf-8") if tgt.exists() else ""
        merged = (prev.rstrip("\n") + "\n\n" + clean_markdown(code)).strip()
        write_with_backup(proj, tgt, merged)
        log(f"вћ• Р”РѕРїРёСЃР°РЅ: {rel_clean}")
    else:
        if act == "PATCH":
            ok_p, res_p = apply_patch(tgt, code)
            if not ok_p:
                STATE["retries"] += 1
                if STATE["retries"] >= MAX_RETRIES:
                    mark_task_in_files(proj, STATE, STATE["current_task"], "FAILED", "РѕС€РёР±РєР° PATCH")
                    return handle_step(payload)
                return {"action": "reply", "text": res_p}
            clean = res_p.strip()
        else:
            clean = clean_markdown(code)

        if "=== NEXT: РґР°Р»СЊС€Рµ ===" not in source[source.rfind(code) :]:
            ok, err = validate_code(rel_clean, clean, MAX_LINES)
            if not ok:
                STATE["retries"] += 1
                log(f"вљ пёЏ Р’Р°Р»РёРґР°С†РёСЏ ({STATE['retries']}/{MAX_RETRIES}): {err}")
                if STATE["retries"] >= MAX_RETRIES:
                    mark_task_in_files(base_proj, STATE, STATE["current_task"], "FAILED", "РѕС€РёР±РєР° РІР°Р»РёРґР°С†РёРё")
                    STATE["task_proj"] = None
                    return handle_step(payload)
                return {"action": "reply", "text": err}

        write_with_backup(proj, tgt, clean)
        log(f"{'в™»пёЏ РџРµСЂРµРїРёСЃР°РЅ' if act in ('REPLACE_ALL', 'OVERWRITE') else 'вњ… РЎРѕС…СЂР°РЅС‘РЅ'}: {rel_clean}")

    tail = source[source.rfind(code) :] if code else source
    if "=== NEXT: РґР°Р»СЊС€Рµ ===" in tail:
        return {"action": "reply", "text": "РґР°Р»СЊС€Рµ (РїСЂРѕРґРѕР»Р¶Р°Р№ С‡РµСЂРµР· APPEND! Р’ РєРѕРЅС†Рµ === NEXT: РґР°Р»СЊС€Рµ === РёР»Рё === DONE ===)"}
    if "=== DONE ===" in tail:
        done_t = STATE["current_task"]
        log(f"рџЏЃ Р“РѕС‚РѕРІРѕ: {done_t}")
        mark_task_in_files(base_proj, STATE, done_t, "DONE")
        git_commit(proj, f"feat: {done_t}")
        git_push_repo_async(proj, log)
        found = _find_global_next_task(base_proj)
        if found:
            return start_task_prompt(*found)
        STATE["task_proj"] = None
        log("рџЋ‰ Р’РЎР• Р—РђР”РђР§Р Р’Р«РџРћР›РќР•РќР«! Р“РѕС‚РѕРІРѕ.")
        try:
            winsound.MessageBeep()
        except Exception:
            pass
        return {"action": "reply", "text": "вњ… Р’СЃРµ Р·Р°РґР°С‡Рё РІС‹РїРѕР»РЅРµРЅС‹!"}
    return {"action": "wait"}

