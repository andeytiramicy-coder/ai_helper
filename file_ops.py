import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

CODE_EXTS = {
    ".py", ".gd", ".cs", ".shader", ".tscn", ".godot",
    ".html", ".css", ".js", ".ts", ".tsx", ".json", ".sql",
    ".cpp", ".c", ".h", ".hpp", ".cmake",
    ".java", ".kt", ".kts", ".yml", ".yaml", ".xml", ".md", ".toml", ".dockerfile",
}
PATCH_PART_RE = re.compile(r"<<<\s*FIND\s*(.*?)\n===\s*REPLACE\s*(.*?)\n>>>\s*END", re.DOTALL)
IGNORE_PROJECTS = {"logs", "unpack", "Работа", ".vscode", ".venv", "venv", "gidhubhelper", "github.com", "static", "ready_plugins"}
SKIP_DIRS = {
    ".backups", ".godot", "Library", "Temp", "Logs", "obj", "build",
    "target", "out", "__pycache__", ".git", ".venv", "venv", ".idea", ".gradle",
}


def _silent_startupinfo():
    import os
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


def _detect_run_hint(proj: Path) -> str:
    if (proj / "gradlew.bat").exists():
        return "gradlew.bat build"
    if (proj / "build.gradle").exists() or (proj / "build.gradle.kts").exists():
        return "gradle build"
    if (proj / "pom.xml").exists():
        return "mvn clean package"
    if (proj / "project.godot").exists():
        return "Открыть project.godot в Godot 4 и нажать F5"
    for entry in ("autopilot.py", "main.py", "app.py", "bot.py", "run.py"):
        if (proj / entry).exists():
            return f"python {entry}"
    return "См. структуру файлов проекта"


def _build_tree_lines(root: Path, prefix: str = "") -> list[str]:
    entries = sorted(
        [
            p for p in root.iterdir()
            if p.name not in SKIP_DIRS
            and p.name not in {"PROJECT_CONTEXT.txt", "tasks.txt", ".env", "all_code.txt", "ALL_CODE.txt", "study_code.txt"}
            and not p.name.startswith(".")
            and p.suffix not in {".zip", ".bak", ".uid", ".db"}
        ],
        key=lambda p: (p.is_file(), p.name.lower()),
    )
    lines: list[str] = []
    for i, entry in enumerate(entries):
        is_last = i == len(entries) - 1
        conn = "└── " if is_last else "├── "
        lines.append(f"{prefix}{conn}{entry.name}{'/' if entry.is_dir() else ''}")
        if entry.is_dir():
            ext = "    " if is_last else "│   "
            lines.extend(_build_tree_lines(entry, prefix + ext))
    return lines


def ensure_project_readme(proj: Path) -> None:
    rm = proj / "README.md"
    if rm.exists() and rm.stat().st_size > 20:
        return
    tree = "\n".join([f"{proj.name}/"] + _build_tree_lines(proj))
    content = (
        f"# {proj.name}\n\n"
        f"**Стек:** `{detect_stack(proj)}`\n\n"
        f"## 🚀 Запуск / Сборка\n\n"
        f"```bash\n{_detect_run_hint(proj)}\n```\n\n"
        f"## 📂 Структура файлов\n\n"
        f"```text\n{tree}\n```\n"
    )
    rm.write_text(content, encoding="utf-8")
