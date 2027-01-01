import difflib
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from guards.iron_shield import atomic_write_py
from text_codec import fix_mojibake

PROJECTS_ROOT = Path(r"C:\Projects")
CODE_EXTS = {
    ".py", ".gd", ".cs", ".shader", ".tscn", ".godot",
    ".html", ".css", ".js", ".ts", ".tsx", ".json", ".sql",
    ".cpp", ".c", ".h", ".hpp", ".cmake",
    ".java", ".kt", ".kts", ".yml", ".yaml", ".xml", ".md", ".toml", ".dockerfile",
}
PATCH_PART_RE = re.compile(r"<<<\s*FIND\s*\n(.*?)\n===\s*REPLACE\s*\n(.*?)\n>>>\s*END", re.DOTALL)
RANGE_RE = re.compile(r"[\[\(:]\s*(\d+)\s*[,:\-]\s*(\d+)\s*[\]\)]?")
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
    "target", "out", "__pycache__", ".git", ".venv", "venv", ".idea", ".gradle", "_archive_trash",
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
    clean_rel = re.sub(r"\s*[\[\(:]\s*\d+.*$", "", rel_path).strip()
    target = (proj / clean_rel).resolve()
    if not target.is_relative_to(proj.resolve()):
        raise ValueError(f"Выход за пределы проекта: {rel_path}")
    return target


def _backup_file(proj: Path, target: Path) -> None:
    if target.exists() and target.is_file():
        bdir = proj / ".backups"
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(target, bdir / f"{target.name}.{stamp}.bak")


def write_with_backup(proj: Path, rel_path: str, content: str, append: bool = False) -> Path:
    target = _safe_target(proj, rel_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    _backup_file(proj, target)
    if append and target.exists():
        old = target.read_text("utf-8", errors="ignore")
        sep = "\n" if old and not old.endswith("\n") else ""
        final_content = old + sep + content
    else:
        final_content = content

    if target.suffix.lower() == ".py":
        atomic_write_py(target, final_content)
    else:
        target.write_text(final_content, encoding="utf-8")
    return target


def smart_delete(proj: Path, raw_target: str, body: str = "") -> tuple[bool, str]:
    target = _safe_target(proj, raw_target)
    if not target.exists():
        return False, f"Файл `{target.name}` не найден для DELETE."

    clean_body = (body or "").strip()
    m_range = RANGE_RE.search(raw_target)

    if m_range:
        lines = target.read_text("utf-8", errors="ignore").splitlines(keepends=True)
        total = len(lines)
        start = max(1, int(m_range.group(1)))
        end = min(total, int(m_range.group(2)))
        if start > total or end < start:
            return False, f"Неверный диапазон строк [{start}, {end}] для `{target.name}` (всего строк: {total})."
        _backup_file(proj, target)
        updated = "".join(lines[: start - 1] + lines[end:])
        if target.suffix.lower() == ".py":
            atomic_write_py(target, updated)
        else:
            target.write_text(updated, encoding="utf-8")
        return True, f"Удалены строки {start}..{end} из {target.name}"

    if not clean_body or clean_body.lower() in ("пусто", "empty"):
        _backup_file(proj, target)
        target.unlink()
        return True, f"Файл {target.name} удалён (бэкап сохранён)"

    src = target.read_text("utf-8", errors="ignore")
    if clean_body not in src:
        first_line = next((ln.strip() for ln in clean_body.splitlines() if ln.strip()), "")
        file_lines = src.splitlines()
        matches = difflib.get_close_matches(first_line, [ln.strip() for ln in file_lines if ln.strip()], n=1, cutoff=0.4)
        if matches:
            best = matches[0]
            idx = next((i for i, ln in enumerate(file_lines) if ln.strip() == best), 0)
            ctx = "\n".join(file_lines[max(0, idx - 1) : min(len(file_lines), idx + 4)])
            return False, (
                f"ОШИБКА DELETE в `{target.name}`: указанный кусок кода не найден.\n"
                f"Не делай READ! На строке {idx + 1} есть похожий код:\n```\n{ctx}\n```\n"
                f"Укажи точные строки в `=== DELETE: {target.name} ===` или диапазон `=== DELETE: {target.name} [start, end] ===`."
            )
        return False, f"ОШИБКА DELETE: фрагмент `{first_line[:60]}` не найден в `{target.name}`."

    _backup_file(proj, target)
    updated = src.replace(clean_body + "\n", "", 1) if (clean_body + "\n") in src else src.replace(clean_body, "", 1)
    if target.suffix.lower() == ".py":
        atomic_write_py(target, updated)
    else:
        target.write_text(updated, encoding="utf-8")
    return True, f"Фрагмент удалён из {target.name}"


def apply_patch(proj: Path, rel_path: str, patch_body: str) -> tuple[bool, str]:
    target = _safe_target(proj, rel_path)
    if not target.exists():
        return False, f"Файл `{rel_path}` не существует. Не делай READ — создай его через `=== CREATE: {rel_path} ===`."

    src = target.read_text("utf-8", errors="ignore")
    body = (patch_body or "").strip()

    if "<<< FIND" in body and "=== REPLACE" in body and ">>> END" not in body:
        body = body + "\n>>> END"

    if "<<< FIND" not in body:
        return False, (
            f"ОШИБКА СТРУКТУРЫ в `=== PATCH: {rel_path} ===`: отсутствует `<<< FIND`.\n"
            f"Не делай READ! Повтори команду по шаблону:\n"
            f"=== PATCH: {rel_path} ===\n<<< FIND\nстарый код\n=== REPLACE\nновый код\n>>> END\n=== END ==="
        )
    if "=== REPLACE" not in body:
        return False, f"ОШИБКА СТРУКТУРЫ в `=== PATCH: {rel_path} ===`: отсутствует `=== REPLACE`."
    if ">>> END" not in body:
        return False, f"ОШИБКА СТРУКТУРЫ в `=== PATCH: {rel_path} ===`: отсутствует `>>> END` перед `=== END ===`."

    parts = PATCH_PART_RE.findall(body)
    if not parts:
        return False, f"ОШИБКА ПОРЯДКА ТЕГОВ в `=== PATCH: {rel_path} ===`."

    updated = src
    for find_txt, repl_txt in parts:
        if find_txt not in updated:
            first_line = next((ln.strip() for ln in find_txt.splitlines() if ln.strip()), "")
            file_lines = updated.splitlines()
            matches = difflib.get_close_matches(first_line, [ln.strip() for ln in file_lines if ln.strip()], n=1, cutoff=0.4)
            if matches:
                best = matches[0]
                idx = next((i for i, ln in enumerate(file_lines) if ln.strip() == best), 0)
                context_block = "\n".join(file_lines[max(0, idx - 1) : min(len(file_lines), idx + 4)])
                return False, (
                    f"ОШИБКА В БЛОКЕ `<<< FIND` для `{rel_path}`: такого текста в файле нет.\n"
                    f"Не делай READ! На строке {idx + 1} написано:\n```\n{context_block}\n```\n"
                    f"Замени `<<< FIND` на эти строки и повтори `=== PATCH: {rel_path} ===`."
                )
            return False, (
                f"ОШИБКА В БЛОКЕ `<<< FIND` для `{rel_path}`: фрагмент `{first_line[:60]}` не найден.\n"
                f"Запроси узкий диапазон `=== READ: {rel_path} ===`."
            )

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
    from i18n import get_lang
    is_en = get_lang() == "EN"
    if (proj / "Assets").exists():
        return "Unity (C# / XR, place scripts in Assets/Scripts/)" if is_en else "Unity (C# / XR, складывай скрипты в Assets/Scripts/)"
    if (proj / "project.godot").exists():
        return "Godot 4 (strictly typed GDScript)" if is_en else "Godot 4 (GDScript со строгой типизацией)"
    if (proj / "build.gradle").exists() or (proj / "build.gradle.kts").exists() or (proj / "pom.xml").exists():
        return "Java / PaperMC Plugin (Gradle / Maven)"
    if (proj / "CMakeLists.txt").exists() or any(proj.rglob("*.cpp")) or any(proj.rglob("*.hpp")):
        return "C++ (modern C++17/20, split into .hpp and .cpp)" if is_en else "C++ (современный C++17/20, разделяй на .hpp и .cpp)"
    if any(proj.glob("*.html")):
        return "Web (HTML / CSS / JS / Python)"
    return "Python (clean modular code)" if is_en else "Python (чистый модульный код)"


def export_context_doc(proj: Path) -> Path:
    from i18n import get_lang
    is_en = get_lang() == "EN"
    ensure_project_cwd(proj)
    files = [
        f.relative_to(proj).as_posix()
        for f in sorted(proj.rglob("*"))
        if f.is_file() and not any(p in SKIP_DIRS for p in f.parts) and f.suffix in CODE_EXTS and f.name != "PROJECT_CONTEXT.txt"
    ]
    outline_section = ""
    try:
        from code_indexer import build_project_outline
        outline_section = "\n" + build_project_outline(proj, max_chars=4000) + "\n"
    except Exception:
        pass

    if is_en:
        ctx = (
            f"PROJECT: {proj} | STACK: {detect_stack(proj)}\n"
            f"UPDATED: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"{outline_section}"
            f"FILES ({len(files)}):\n" + "\n".join(f"- {f}" for f in files) + "\n"
        )
    else:
        ctx = (
            f"ПРОЕКТ: {proj} | СТЕК: {detect_stack(proj)}\n"
            f"ОБНОВЛЕНО: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"{outline_section}"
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
