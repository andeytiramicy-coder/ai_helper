from pathlib import Path
import re

from core.task_sanitizer import validate_task_sanity

HELPER_DIR = Path(__file__).parent
ACTIVE_FILE = HELPER_DIR / "active_project.txt"
PROJECTS_ROOT = Path(r"C:\Projects")


def normalize_task_key(line: str) -> str:
    s = re.sub(r"^\[(?:DONE|FAILED|SKIPPED)\]\s*", "", line.strip(), flags=re.IGNORECASE)
    s = re.sub(r"\s*\([^()]*\)\s*$", "", s)
    return re.sub(r"\s+", " ", s).lower()


def _ensure_project_prefix(line: str, default_project: str) -> str:
    s = re.sub(r"^[-*•]\s+|\d+[\.\)]\s+", "", line.strip()).strip()
    if not s:
        return ""
    m = re.match(r"^\s*Проект\s*:\s*([a-zA-Z0-9_.-]+)\s*(?:\|\s*(.*))?$", s, re.IGNORECASE)
    if m:
        proj_name = m.group(1).strip() or default_project or "ai_helper"
        body_txt = (m.group(2) or "").strip()
        return f"Проект: {proj_name} | {body_txt}" if body_txt else ""
    proj = (default_project or "ai_helper").strip() or "ai_helper"
    return f"Проект: {proj} | {s}"


def append_unique_tasks(
    target: Path,
    raw_lines: list[str],
    max_batch: int = 16,
    default_project: str | None = None,
) -> int:
    if target.name.lower() == "tasks.txt":
        proj_name = (default_project or target.parent.name or "ai_helper").strip() or "ai_helper"
    else:
        proj_name = (default_project or target.name or "ai_helper").strip() or "ai_helper"

    unified_tf = HELPER_DIR.parent / "tasks.txt"
    unified_tf.parent.mkdir(parents=True, exist_ok=True)
    existing_text = unified_tf.read_text("utf-8") if unified_tf.exists() else "# Очередь задач\n"
    seen = {
        normalize_task_key(l)
        for l in existing_text.splitlines()
        if l.strip() and not l.strip().startswith("#")
    }
    added: list[str] = []
    for raw in raw_lines:
        s = _ensure_project_prefix(raw, proj_name)
        if not s or s.startswith("#"):
            continue
        is_sane, _reason = validate_task_sanity(s)
        if not is_sane:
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
        unified_tf.write_text(prefix + "\n".join(added) + "\n", encoding="utf-8")
        try:
            from tracker_excel import record_task_event
            for item in added:
                m = re.match(r"^\s*Проект\s*:\s*([a-zA-Z0-9_.-]+)\s*\|", item, re.IGNORECASE)
                item_proj = m.group(1).strip() if m else proj_name
                record_task_event(item_proj, item, "В ОЧЕРЕДИ")
        except Exception:
            pass
    return len(added)


def get_next_task(proj: Path) -> str | None:
    tf = proj / "tasks.txt"
    if not tf.exists():
        tf.write_text("# Очередь задач\n", encoding="utf-8")
        return None
    for line in tf.read_text("utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith(("[DONE]", "[FAILED]", "[SKIPPED]", "#")):
            m = re.match(r"^\s*Проект\s*:\s*([a-zA-Z0-9_.-]+)", s, re.IGNORECASE)
            if m:
                target = PROJECTS_ROOT / m.group(1)
                target.mkdir(parents=True, exist_ok=True)
                ACTIVE_FILE.write_text(str(target), encoding="utf-8")
            return s
    return None


def mark_task_in_files(proj: Path, state: dict, task: str, status: str, reason: str = "") -> None:
    targets = {proj / "tasks.txt", HELPER_DIR / "tasks.txt"}
    if state.get("task_proj"):
        targets.add(Path(state["task_proj"]) / "tasks.txt")
    if state.get("queue_proj"):
        targets.add(Path(state["queue_proj"]) / "tasks.txt")
    target_key = normalize_task_key(task)
    for tf in targets:
        if not tf.exists():
            continue
        lines = tf.read_text("utf-8").splitlines()
        new_lines: list[str] = []
        changed = False
        for line in lines:
            if line.strip() and not line.strip().startswith("#") and normalize_task_key(line) == target_key:
                changed = True
                if status != "DONE":
                    new_lines.append(f"[{status}] {task}" + (f" ({reason})" if reason else ""))
            else:
                new_lines.append(line)
        if changed:
            tf.write_text("\n".join(new_lines) + ("\n" if new_lines else ""), encoding="utf-8")
    state["current_task"], state["retries"] = None, 0


def find_global_next_task(current_proj: Path, ignore_dirs: set[str], log_fn) -> tuple[Path, str] | None:
    nxt = get_next_task(current_proj)
    if nxt:
        m = re.match(r"^\s*Проект\s*:\s*([a-zA-Z0-9_.-]+)", nxt, re.IGNORECASE)
        if m:
            target = PROJECTS_ROOT / m.group(1)
            target.mkdir(parents=True, exist_ok=True)
            return target, nxt
        return current_proj, nxt
    if not PROJECTS_ROOT.exists():
        return None
    for d in sorted(PROJECTS_ROOT.iterdir(), key=lambda x: x.name.lower()):
        if not d.is_dir() or d.name.startswith(".") or d.name in ignore_dirs or d == current_proj:
            continue
        t = get_next_task(d)
        if t:
            ACTIVE_FILE.write_text(str(d), encoding="utf-8")
            log_fn(f"🌐 Автопереключение на очередь проекта: {d.name}")
            return d, t
    return None
