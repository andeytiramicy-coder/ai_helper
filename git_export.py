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
