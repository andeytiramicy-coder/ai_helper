import ast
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

def export_context_doc(proj: Path) -> None:
    if not proj.exists() or not proj.is_dir():
        return
    ensure_project_readme(proj)
    files_list, blocks = [], []
    for f in sorted(proj.rglob("*")):
        if not f.is_file() or any(part in SKIP_DIRS for part in f.parts):
            continue
        if f.suffix in CODE_EXTS and f.name not in {"PROJECT_CONTEXT.txt", "study_code.txt", "ALL_CODE.txt"}:
            rel = f.relative_to(proj).as_posix()
            files_list.append(f"- {rel}")
            blocks.append(f"{'='*50}\nФАЙЛ: {rel}\n{'='*50}\n{f.read_text('utf-8', errors='ignore')}")
    header = (
        f"ПРОЕКТ: {proj} | СТЕК: {detect_stack(proj)}\n"
        f"ОБНОВЛЕНО: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"ФАЙЛЫ ({len(files_list)}):\n" + "\n".join(files_list) + "\n\n"
    )
    out_file = proj / "PROJECT_CONTEXT.txt"
    new_text = header + "\n\n".join(blocks)
    if out_file.exists():
        old_lines = out_file.read_text("utf-8", errors="ignore").splitlines()
        new_lines = new_text.splitlines()
        if len(old_lines) == len(new_lines) and old_lines[2:] == new_lines[2:]:
            return
    out_file.write_text(new_text, encoding="utf-8")

def ensure_all_projects_readme(root_dir: Path) -> None:
    if not root_dir.exists():
        return
    for d in sorted(root_dir.iterdir()):
        if d.is_dir() and d.name not in IGNORE_PROJECTS and not d.name.startswith("."):
            ensure_project_readme(d)

def ensure_all_projects_context(root_dir: Path) -> None:
    if not root_dir.exists():
        return
    for d in sorted(root_dir.iterdir()):
        if not d.is_dir() or d.name in IGNORE_PROJECTS or d.name.startswith("."):
            continue
        ctx_file = d / "PROJECT_CONTEXT.txt"
        src_files = [
            f for f in d.rglob("*")
            if f.is_file()
            and not any(part in SKIP_DIRS for part in f.parts)
            and f.suffix in CODE_EXTS
            and f.name not in {"PROJECT_CONTEXT.txt", "study_code.txt", "ALL_CODE.txt"}
        ]
        if not src_files:
            continue
        if not ctx_file.exists():
            export_context_doc(d)
            continue
        ctx_mtime = ctx_file.stat().st_mtime
        if any(f.stat().st_mtime > ctx_mtime for f in src_files):
            export_context_doc(d)

def apply_patch(tgt: Path, raw_patch: str) -> tuple[bool, str]:
    if not tgt.exists():
        return False, f"Файл {tgt.name} не найден. Создай его через === CREATE: {tgt.as_posix()} ===."
    content = tgt.read_text("utf-8").replace("\r\n", "\n").replace("\t", "    ")
    parts = PATCH_PART_RE.findall(raw_patch.replace("\xa0", " ").replace("\r\n", "\n").replace("\t", "    "))
    if not parts:
        return False, "Неверный формат PATCH. Используй <<< FIND ... === REPLACE ... >>> END."
    for old_chunk, new_chunk in parts:
        if old_chunk not in content:
            return False, f"Фрагмент не найден в {tgt.name}. Актуальный текст:\n```text\n{content}\n```\nПовтори PATCH."
        content = content.replace(old_chunk, new_chunk, 1)
    return True, content

def append_audit_report(proj: Path, action: str, tgt: Path, lines_before: int, lines_after: int, status: str = "OK", note: str = "") -> None:
    try:
        log_dir = Path(r"C:\Projects\ai_helper\logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = (
            f"[{ts}] [{status}] Проект: {proj.name} | {action} -> {tgt.resolve()} | "
            f"строк: {lines_before} -> {lines_after}" + (f" | {note}" if note else "")
        )
        with (log_dir / "tasks_report.log").open("a", encoding="utf-8") as f:
            f.write(entry + "\n")
    except Exception:
        pass

def write_with_backup(proj: Path, tgt: Path, clean_code: str) -> None:
    tgt.parent.mkdir(parents=True, exist_ok=True)
    bak_file: Path | None = None
    lines_before = len(tgt.read_text("utf-8", errors="ignore").splitlines()) if tgt.exists() else 0
    if tgt.exists():
        bak_dir = proj / ".backups"
        bak_dir.mkdir(exist_ok=True)
        bak_file = bak_dir / f"{tgt.name}.{datetime.now().strftime('%H%M%S')}.bak"
        shutil.copy2(tgt, bak_file)
    tgt.write_text(clean_code + "\n", encoding="utf-8")
    lines_after = len(tgt.read_text("utf-8", errors="ignore").splitlines())
    if tgt.suffix == ".py":
        try:
            ast.parse(tgt.read_text("utf-8"), filename=str(tgt))
        except SyntaxError as e:
            if bak_file and bak_file.exists():
                shutil.copy2(bak_file, tgt)
            append_audit_report(proj, "WRITE_FAIL", tgt, lines_before, lines_after, "SYNTAX_ERROR", f"line {e.lineno}: {e.msg}")
            raise ValueError(f"Синтаксическая ошибка в {tgt.name} (строка {e.lineno}): {e.msg}") from e
    append_audit_report(proj, "WRITE", tgt, lines_before, lines_after, "OK")
    export_context_doc(proj)
