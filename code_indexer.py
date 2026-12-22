import ast
import re
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".backups", "_archive_trash", ".idea", "node_modules"}


def _parse_py_outline(py_path: Path) -> tuple[str, list[str]]:
    try:
        src = py_path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src, filename=str(py_path))
    except Exception as e:
        return f"Ошибка синтаксиса: {e}", []

    doc = ast.get_docstring(tree) or ""
    summary = doc.strip().splitlines()[0][:90] if doc.strip() else ""
    if not summary:
        for line in src.splitlines()[:5]:
            s = line.strip()
            if s.startswith("#") and len(s) > 2:
                summary = s.lstrip("# ").strip()[:90]
                break

    items: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            end_ln = getattr(node, "end_lineno", node.lineno)
            items.append(f"  class {node.name} [{node.lineno}..{end_ln}]")
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    s_end = getattr(sub, "end_lineno", sub.lineno)
                    items.append(f"    def {sub.name}() [{sub.lineno}..{s_end}]")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end_ln = getattr(node, "end_lineno", node.lineno)
            items.append(f"  def {node.name}() [{node.lineno}..{end_ln}]")

    return summary, items


def build_project_outline(project_dir: Path, max_chars: int = 3200) -> str:
    lines: list[str] = [f"=== КАРТА МОДУЛЕЙ ({project_dir.name}) ==="]
    for f in sorted(project_dir.rglob("*.py")):
        if any(part in SKIP_DIRS or part.startswith(".") for part in f.relative_to(project_dir).parts):
            continue
        rel = f.relative_to(project_dir).as_posix()
        total_lines = len(f.read_text(encoding="utf-8", errors="ignore").splitlines())
        summary, items = _parse_py_outline(f)
        header = f"📄 {rel} ({total_lines} стр.)" + (f" — {summary}" if summary else "")
        lines.append(header)
        lines.extend(items[:18])
        if len(items) > 18:
            lines.append(f"  ... ещё {len(items) - 18} элементов")

    result = "\n".join(lines)
    if len(result) > max_chars:
        result = result[:max_chars] + "\n... (оглавление сокращено по лимиту)"
    return result


def read_file_slice(file_path: Path, raw_target: str, default_window: int = 55, max_chars: int = 2400) -> str:
    """
    Поддерживает форматы:
    - 'hub_ui.py' -> отдаёт оглавление файла + первые 40 строк
    - 'hub_ui.py' или 'hub_ui.py:45-95' -> отдаёт строго строки 45..95 с номерами
    """
    if not file_path.exists() or not file_path.is_file():
        return f"❌ Файл не найден: {file_path.name}"

    all_lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()
    total = len(all_lines)

    m = re.search(r"[\[\(:]\s*(\d+)\s*[,:\-]\s*(\d+)\s*[\]\)]?", raw_target)
    if m:
        start = max(1, int(m.group(1)))
        end = min(total, int(m.group(2)))
        if end < start:
            end = min(total, start + default_window)
        slice_lines = [f"{idx}: {all_lines[idx - 1]}" for idx in range(start, end + 1)]
        body = "\n".join(slice_lines)[:max_chars]
        return (
            f"=== {file_path.name} [строки {start}..{end} из {total}] ===\n"
            f"{body}\n"
            f"=== END ==="
        )

    # Если диапазон не указан — сначала выдаём компактный паспорт файла и первые 35 строк
    head_intro = ""
    if file_path.suffix == ".py":
        summary, items = _parse_py_outline(file_path)
        outline_txt = "\n".join(items) if items else "  (функции верхнего уровня не найдены)"
        head_intro = (
            f"📋 ОГЛАВЛЕНИЕ {file_path.name} ({total} стр.)"
            + (f" — {summary}" if summary else "")
            + f":\n{outline_txt}\n\n"
        )

    preview_end = min(total, 35)
    preview = "\n".join(f"{i}: {all_lines[i - 1]}" for i in range(1, preview_end + 1))
    out = f"{head_intro}--- Начало файла (1..{preview_end}) ---\n{preview}"
    if total > preview_end:
        out += f"\n\n💡 Чтобы прочитать нужный кусок без обрезки, запроси: === READ: {file_path.name} [start, end] ==="
    return out[:max_chars]
