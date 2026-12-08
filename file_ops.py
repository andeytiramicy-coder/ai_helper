import re, shutil, subprocess
from datetime import datetime
from pathlib import Path

CODE_EXTS = {".py", ".gd", ".cs", ".shader", ".tscn", ".godot", ".html", ".css", ".js", ".json", ".sql", ".cpp", ".c", ".h", ".hpp", ".cmake"}
PATCH_PART_RE = re.compile(r"<<<\s*FIND\s*(.*?)\n===\s*REPLACE\s*(.*?)\n>>>\s*END", re.DOTALL)


def init_git_repo(proj: Path) -> bool:
    if (proj / ".git").exists():
        return False
    try:
        (proj / ".gitignore").write_text(".backups/\n.godot/\nLibrary/\nTemp/\nLogs/\nobj/\nbuild/\n__pycache__/\n", encoding="utf-8")
        subprocess.run(["git", "init"], cwd=proj, capture_output=True)
        subprocess.run(["git", "add", "."], cwd=proj, capture_output=True)
        subprocess.run(["git", "commit", "-m", "init: project created"], cwd=proj, capture_output=True)
        return True
    except Exception:
        return False


def git_commit(proj: Path, msg: str) -> None:
    try:
        subprocess.run(["git", "add", "."], cwd=proj, capture_output=True)
        subprocess.run(["git", "commit", "-m", msg[:72]], cwd=proj, capture_output=True)
    except Exception:
        pass


def detect_stack(proj: Path) -> str:
    if (proj / "Assets").exists():
        return "Unity (C# / XR, складывай скрипты в Assets/Scripts/)"
    if (proj / "project.godot").exists():
        return "Godot 4 (GDScript со строгой типизацией)"
    if (proj / "CMakeLists.txt").exists() or any(proj.rglob("*.cpp")) or any(proj.rglob("*.hpp")):
        return "C++ (современный C++17/20, разделяй на .hpp и .cpp)"
    if any(proj.glob("*.html")):
        return "Web (HTML / CSS / JS / Python)"
    return "Python (чистый модульный код)"


def export_context_doc(proj: Path) -> None:
    files_list, blocks = [], []
    skip_dirs = {".backups", ".godot", "Library", "Temp", "Logs", "obj", "build", "__pycache__", ".git", ".venv"}
    for f in sorted(proj.rglob("*")):
        if not f.is_file() or any(part in skip_dirs for part in f.parts):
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
    (proj / "PROJECT_CONTEXT.txt").write_text(header + "\n\n".join(blocks), encoding="utf-8")


def apply_patch(tgt: Path, raw_patch: str) -> tuple[bool, str]:
    if not tgt.exists():
        return False, f"Файл {tgt.name} не найден. Создай его через === CREATE: {tgt.as_posix()} ===."
    content = tgt.read_text("utf-8").replace("\(\r\\)n", "\n").replace("\t", "    ")
    parts = PATCH_PART_RE.findall(raw_patch.replace("\xa0", " ").replace("\(\r\\)n", "\n").replace("\t", "    "))
    if not parts:
        return False, "Неверный формат PATCH. Используй <<< FIND ... === REPLACE ... >>> END."
    for old_chunk, new_chunk in parts:
        if old_chunk not in content:
            return False, f"Фрагмент не найден в {tgt.name}. Актуальный текст:\n```text\n{content}\n```\nПовтори PATCH."
        content = content.replace(old_chunk, new_chunk, 1)
    return True, content


def write_with_backup(proj: Path, tgt: Path, clean_code: str) -> None:
    tgt.parent.mkdir(parents=True, exist_ok=True)
    if tgt.exists():
        bak_dir = proj / ".backups"
        bak_dir.mkdir(exist_ok=True)
        shutil.copy2(tgt, bak_dir / f"{tgt.name}.{datetime.now().strftime('%H%M%S')}.bak")
        tgt.write_text("", encoding="utf-8")
    tgt.write_text(clean_code + "\n", encoding="utf-8")
    export_context_doc(proj)
