import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from text_codec import fix_mojibake

PROJECTS_ROOT = Path(r"C:\Projects")
CODE_EXTS = {
    ".py", ".gd", ".cs", ".shader", ".tscn", ".godot",
    ".html", ".css", ".js", ".ts", ".tsx", ".json", ".sql",
    ".cpp", ".c", ".h", ".hpp", ".cmake",
    ".java", ".kt", ".kts", ".yml", ".yaml", ".xml", ".md", ".toml", ".dockerfile",
}
PATCH_PART_RE = re.compile(r"<<<\s*FIND\s*\n(.*?)\n===\s*REPLACE\s*\n(.*?)\n>>>\s*END", re.DOTALL)
PROJECT_PREFIX_RE = re.compile(
    r"^\s*(?:\[(?:DONE|FAILED|SKIPPED)\]\s*)?Проект\s*:\s*([a-zA-Z0-9_.-]+)\s*(?:\|\s*(.*))?$",
    re.IGNORECASE,
)
OPEN_CMD_RE = re.compile(
    r"===\s*(CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ):\s*([^\n=]+?)\s*===",
    re.IGNORECASE,
)
IGNORE_PROJECTS = {"logs", "unpack", "Работа", ".vscode", ".venv", "venv", "gidhubhelper", "github.com", "static", "ready_plugins"}
SKIP_DIRS = {
    ".backups", ".godot", "Library", "Temp", "Logs", "obj", "build",
    "target", "out", "__pycache__", ".git", ".venv", "venv", ".idea", ".gradle",
}


def parse_project_task(task: str, default_proj: Path | None = None) -> tuple[Path, str]:
    base = default_proj or (PROJECTS_ROOT / "ai_helper")
    cleaned = fix_mojibake((task or "").strip())
    m = PROJECT_PREFIX_RE.match(cleaned)
    if not m:
        return base, cleaned
    proj_name = m.group(1).strip()
    clean_task = (m.group(2) or "").strip() or cleaned
    target_dir = PROJECTS_ROOT / proj_name
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir, clean_task


def ensure_project_cwd(proj: Path) -> Path:
    proj.mkdir(parents=True, exist_ok=True)
    try:
        if Path(os.getcwd()).resolve() != proj.resolve():
            os.chdir(proj)
    except Exception:
        pass
    return proj


def auto_close_unclosed_blocks(source: str) -> str:
    if not source:
        return source
    text = fix_mojibake(source).replace("\xa0", " ").replace("\r\n", "\n").replace("\r", "\n")
    opens = list(OPEN_CMD_RE.finditer(text))
    if not opens:
        return text
    last_open = opens[-1]
    tail = text[last_open.end():]
    if "=== END ===" not in tail:
        body = re.sub(r"\n```[a-zA-Z0-9_+-]*\s*$", "", tail.rstrip())
        text = text[:last_open.end()] + body + "\n=== END ===\n=== NEXT: дальше ==="
    return text


def _safe_target(proj: Path, rel_path: str) -> Path:
    ensure_project_cwd(proj)
    target = (proj / rel_path.strip()).resolve()
    if not target.is_relative_to(proj.resolve()):
        raise ValueError(f"Выход за пределы проекта: {rel_path}")
    return target


def write_with_backup(proj: Path, rel_path: str, content: str, append: bool = False) -> Path:
    target = _safe_target(proj, rel_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        bdir = proj / ".backups"
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(target, bdir / f"{target.name}.{stamp}.bak")
    if append and target.exists():
        old = target.read_text("utf-8", errors="ignore")
        sep = "\n" if old and not old.endswith("\n") else ""
        target.write_text(old + sep + content, encoding="utf-8")
    else:
        target.write_text(content, encoding="utf-8")
    return target


def apply_patch(proj: Path, rel_path: str, patch_body: str) -> tuple[bool, str]:
    target = _safe_target(proj, rel_path)
    if not target.exists():
        return False, f"Файл {rel_path} не найден для PATCH"
    src = target.read_text("utf-8", errors="ignore")
    parts = PATCH_PART_RE.findall(patch_body)
    if not parts:
        return False, "Не найден блок <<< FIND ... === REPLACE ... >>> END"
    updated = src
    for find_txt, repl_txt in parts:
        if find_txt not in updated:
            return False, f"Фрагмент не найден в {rel_path}: {find_txt[:80]}..."
        updated = updated.replace(find_txt, repl_txt, 1)
    write_with_backup(proj, rel_path, updated, append=False)
    return True, "OK"


def _silent_startupinfo():
    if os.name != "nt":
        return None
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    return si


def init_git_repo(proj: Path) -> bool:
    if (proj / ".git").exists():
        return False
    no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    si = _silent_startupinfo()
    try:
        (proj / ".gitignore").write_text(".backups/\n.godot/\nLibrary/\nTemp/\nLogs/\nobj/\nbuild/\n__pycache__/\n", encoding="utf-8")
        subprocess.run(["git", "init"], cwd=proj, capture_output=True, creationflags=no_win, startupinfo=si)
        subprocess.run(["git", "add", "."], cwd=proj, capture_output=True, creationflags=no_win, startupinfo=si)
        subprocess.run(["git", "commit", "-m", "init: project created"], cwd=proj, capture_output=True, creationflags=no_win, startupinfo=si)
        return True
    except Exception:
        return False


def git_commit(proj: Path, msg: str) -> None:
    no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    si = _silent_startupinfo()
    try:
        subprocess.run(["git", "add", "."], cwd=proj, capture_output=True, creationflags=no_win, startupinfo=si)
        subprocess.run(["git", "commit", "-m", msg[:72]], cwd=proj, capture_output=True, creationflags=no_win, startupinfo=si)
    except Exception:
        pass


def detect_stack(proj: Path) -> str:
    if (proj / "Assets").exists():
        return "Unity (C# / XR, складывай скрипты в Assets/Scripts/)"
    if (proj / "project.godot").exists():
        return "Godot 4 (GDScript со строгой типизацией)"
    if (proj / "build.gradle").exists() or (proj / "build.gradle.kts").exists() or (proj / "pom.xml").exists():
        return "Java / PaperMC Plugin (Gradle / Maven)"
    if (proj / "CMakeLists.txt").exists() or any(proj.rglob("*.cpp")) or any(proj.rglob("*.hpp")):
        return "C++ (современный C++17/20, разделяй на .hpp и .cpp)"
    if any(proj.glob("*.html")):
        return "Web (HTML / CSS / JS / Python)"
    return "Python (чистый модульный код)"


def export_context_doc(proj: Path) -> Path:
    ensure_project_cwd(proj)
    files = [
        f.relative_to(proj).as_posix()
        for f in sorted(proj.rglob("*"))
        if f.is_file() and not any(p in SKIP_DIRS for p in f.parts) and f.suffix in CODE_EXTS and f.name != "PROJECT_CONTEXT.txt"
    ]
    ctx = (
        f"ПРОЕКТ: {proj} | СТЕК: {detect_stack(proj)}\n"
        f"ОБНОВЛЕНО: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"ФАЙЛЫ ({len(files)}):\n" + "\n".join(f"- {f}" for f in files) + "\n"
    )
    out = proj / "PROJECT_CONTEXT.txt"
    out.write_text(ctx, encoding="utf-8")
    return out


def ensure_all_projects_context(root: Path = PROJECTS_ROOT) -> None:
    if not root.exists():
        return
    for d in root.iterdir():
        if d.is_dir() and not d.name.startswith(".") and d.name not in IGNORE_PROJECTS:
            if not (d / "PROJECT_CONTEXT.txt").exists():
                export_context_doc(d)
