import io
import json
import os
import subprocess
import threading
import zipfile
from pathlib import Path
from github_whitelist import is_project_allowed

_NO_WIN_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_SI = subprocess.STARTUPINFO() if os.name == "nt" else None
if _SI is not None:
    _SI.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    _SI.wShowWindow = 0

def _run_silent(cmd: list[str], cwd: Path, **kwargs) -> subprocess.CompletedProcess:
    kwargs.setdefault("capture_output", True)
    kwargs.setdefault("text", True)
    kwargs.setdefault("creationflags", _NO_WIN_FLAGS)
    if _SI is not None:
        kwargs.setdefault("startupinfo", _SI)
    return subprocess.run(cmd, cwd=cwd, **kwargs)

GITHUB_USER = "andeytiramicy-coder"
GITHUB_EMAIL = "andeytiramicy-coder@https://github.com"

SKIP_DIRS = {
    ".backups", ".godot", "Library", "Temp", "Logs", "obj",
    "__pycache__", ".venv", "venv", "logs", "reports",
    ".git", ".idea", ".vscode", ".gradle", "build", "target", "out",
}
SKIP_FILES = {
    "PROJECT_CONTEXT.txt", "tasks.txt", ".env",
    "all_code.txt", "ALL_CODE.txt", "study_code.txt", "xyita.html", "affff.html",
}
IGNORE_PROJECTS = {
    "logs", "unpack", "Работа", ".vscode", ".venv", "venv",
    "gidhubhelper", "github.com", "static", "ready_plugins",
}

def _ensure_gitignore(proj: Path) -> None:
    gi = proj / ".gitignore"
    required = [
        ".env", ".venv/", "venv/", "__pycache__/", ".backups/",
        "logs/", "reports/", "tasks.txt", "PROJECT_CONTEXT.txt",
        "*.zip", "*.uid", "*.bak", "*.db", "*.jar",
        ".gradle/", "build/", "target/", "out/",
        "all_code.txt", "ALL_CODE.txt", "study_code.txt", "xyita.html", "affff.html",
    ]
    existing = gi.read_text("utf-8").splitlines() if gi.exists() else []
    merged = list(existing)
    for item in required:
        if item not in merged:
            merged.append(item)
    gi.write_text("\n".join(merged).strip() + "\n", encoding="utf-8")

def _ensure_git_identity(proj: Path) -> None:
    name_res = _run_silent(["git", "config", "user.name"], cwd=proj)
    if not name_res.stdout.strip():
        _run_silent(["git", "config", "user.name", GITHUB_USER], cwd=proj)
    email_res = _run_silent(["git", "config", "user.email"], cwd=proj)
    if not email_res.stdout.strip():
        _run_silent(["git", "config", "user.email", GITHUB_EMAIL], cwd=proj)

def _build_ascii_tree(root: Path, prefix: str = "") -> list[str]:
    entries = sorted(
        [
            p for p in root.iterdir()
            if p.name not in SKIP_DIRS and p.name not in SKIP_FILES
            and not p.name.startswith(".") and p.suffix not in {".zip", ".bak", ".uid", ".db", ".jar"}
        ],
        key=lambda p: (p.is_file(), p.name.lower()),
    )
    lines: list[str] = []
    for i, entry in enumerate(entries):
        is_last = i == len(entries) - 1
        lines.append(f"{prefix}{'└── ' if is_last else '├── '}{entry.name}{'/' if entry.is_dir() else ''}")
        if entry.is_dir():
            lines.extend(_build_ascii_tree(entry, prefix + ("    " if is_last else "│   ")))
    return lines

def _update_readme_architecture(proj: Path) -> None:
    tree_lines = [f"{proj.name}/"] + _build_ascii_tree(proj)
    arch_block = "## 📂 Архитектура проекта\n\n```text\n" + "\n".join(tree_lines) + "\n```\n"
    rm = proj / "README.md"
    if rm.exists():
        txt = rm.read_text("utf-8", errors="ignore")
        if "## 📂 Архитектура проекта" in txt:
            rm.write_text(txt.split("## 📂 Архитектура проекта")[0].rstrip() + "\n\n" + arch_block, encoding="utf-8")
        elif "## System Architecture" not in txt and "## Architecture" not in txt and "## Project Structure" not in txt:
            rm.write_text(txt.rstrip() + "\n\n" + arch_block, encoding="utf-8")
    else:
        rm.write_text(f"# {proj.name}\n\n{arch_block}", encoding="utf-8")

def _ensure_github_remote(proj: Path) -> tuple[bool, str]:
    repo_url = "/".join(["https://github.com", GITHUB_USER, f"{proj.name}.git"])
    cur_res = _run_silent(["git", "remote", "get-url", "origin"], cwd=proj)
    if cur_res.returncode == 0:
        if cur_res.stdout.strip() != repo_url:
            _run_silent(["git", "remote", "set-url", "origin", repo_url], cwd=proj)
        return True, ""
    view_res = _run_silent(["gh", "repo", "view", f"{GITHUB_USER}/{proj.name}"], cwd=proj, timeout=15)
    if view_res.returncode == 0:
        _run_silent(["git", "remote", "add", "origin", repo_url], cwd=proj)
        return True, ""
    return False, "репозиторий не создан на GitHub (создай его вручную перед автопушем)"
def git_push_repo(proj: Path, remote: str = "") -> str:
    if not proj.exists() or not proj.is_dir():
        return f"❌ Проект {proj.name} не найден."
    if not is_project_allowed(proj.name):
        return f"🚫 [{proj.name}] Пропущен (не в белом списке GitHub)."

    _ensure_gitignore(proj)
    if not (proj / ".git").exists():
        _run_silent(["git", "init"], cwd=proj)
    _ensure_git_identity(proj)
    _update_readme_architecture(proj)

    if remote.strip():
        has_origin = _run_silent(["git", "remote", "get-url", "origin"], cwd=proj).returncode == 0
        cmd = ["git", "remote", "set-url", "origin", remote.strip()] if has_origin else ["git", "remote", "add", "origin", remote.strip()]
        _run_silent(cmd, cwd=proj)
    else:
        ok, err = _ensure_github_remote(proj)
        if not ok:
            return f"⚠️ [{proj.name}] {err}"

    _run_silent(["git", "add", "."], cwd=proj)
    _run_silent(["git", "commit", "-m", "chore: sync project files"], cwd=proj)
    res = _run_silent(["git", "push", "-u", "origin", "HEAD", "--force"], cwd=proj, timeout=45)
    if res.returncode == 0:
        return f"✅ [{proj.name}] Успешно отправлено на GitHub!"
    err_msg = (res.stderr or res.stdout or "").strip().splitlines()
    return f"❌ [{proj.name}] Ошибка push: {err_msg[-1] if err_msg else res.returncode}"


def git_push_all_projects(projects_root: Path) -> str:
    if not projects_root.exists():
        return f"❌ Папка {projects_root} не найдена."
    results: list[str] = []
    for d in sorted(projects_root.iterdir()):
        if not d.is_dir() or d.name.startswith(".") or d.name in IGNORE_PROJECTS:
            continue
        if is_project_allowed(d.name):
            results.append(git_push_repo(d))
    return "\n".join(results) if results else "ℹ️ Нет разрешённых проектов для отправки на GitHub."


_WARNED_NOT_ALLOWED: set[str] = set()

def auto_commit_verified(target_proj: Path | str, task_text: str) -> tuple[bool, str]:
    """Безопасный git add -A && git commit с текстом задачи только при наличии изменений."""
    proj = Path(target_proj).resolve()
    if not proj.exists() or not proj.is_dir():
        return False, "Проект не найден"

    _ensure_gitignore(proj)
    if not (proj / ".git").exists():
        _run_silent(["git", "init"], cwd=proj)
    _ensure_git_identity(proj)

    status_res = _run_silent(["git", "status", "--porcelain"], cwd=proj)
    if status_res.returncode != 0:
        return False, (status_res.stderr or status_res.stdout or "git status error").strip()
    if not status_res.stdout.strip():
        return False, "Нет изменений для коммита"

    _run_silent(["git", "add", "-A"], cwd=proj)
    clean_task = " ".join((task_text or "").strip().split())
    if len(clean_task) > 160:
        clean_task = clean_task[:157] + "..."
    commit_msg = f"verified({proj.name}): {clean_task}" if clean_task else f"verified({proj.name}): task completed"

    commit_res = _run_silent(["git", "commit", "-m", commit_msg], cwd=proj)
    if commit_res.returncode == 0:
        return True, commit_msg
    err = (commit_res.stderr or commit_res.stdout or "").strip()
    return False, err or f"git commit exit code {commit_res.returncode}"


def git_push_repo_async(proj: Path, log_fn=print, silent_skip: bool = True) -> None:
    def _worker() -> None:
        try:
            if silent_skip and not is_project_allowed(proj.name):
                if proj.name not in _WARNED_NOT_ALLOWED:
                    _WARNED_NOT_ALLOWED.add(proj.name)
                    log_fn(f"🚫 [{proj.name}] Пропущен авто-push (не в белом списке GitHub — далее без повторов).")
                return
            log_fn(git_push_repo(proj))
        except Exception as exc:
            log_fn(f"⚠️ [{proj.name}] Ошибка фонового Git Push: {exc}")

    threading.Thread(target=_worker, daemon=True).start()


def build_project_zip(proj: Path) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(proj.rglob("*")):
            if not f.is_file() or any(part in SKIP_DIRS for part in f.parts):
                continue
            if f.name in SKIP_FILES or f.suffix in {".zip", ".bak", ".uid", ".db"}:
                continue
            zf.write(f, f.relative_to(proj).as_posix())
    return buf.getvalue()
