import ast
import json
import re
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".backups", "_archive_trash", ".idea", "node_modules"}


def _format_func_sig(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    args_list: list[str] = []
    all_args = list(node.args.posonlyargs) + list(node.args.args)
    defaults_offset = len(all_args) - len(node.args.defaults)
    for idx, arg in enumerate(all_args):
        if arg.arg in ("self", "cls"):
            args_list.append(arg.arg)
            continue
        part = arg.arg
        if arg.annotation is not None:
            try:
                part += f": {ast.unparse(arg.annotation)}"
            except Exception:
                pass
        if idx >= defaults_offset:
            part += "=..."
        args_list.append(part)
    if node.args.vararg:
        args_list.append(f"*{node.args.vararg.arg}")
    for kw_idx, kw in enumerate(node.args.kwonlyargs):
        part = kw.arg
        if kw.annotation is not None:
            try:
                part += f": {ast.unparse(kw.annotation)}"
            except Exception:
                pass
        if kw_idx < len(node.args.kw_defaults) and node.args.kw_defaults[kw_idx] is not None:
            part += "=..."
        args_list.append(part)
    if node.args.kwarg:
        args_list.append(f"**{node.args.kwarg.arg}")

    ret = ""
    if node.returns is not None:
        try:
            ret = f" -> {ast.unparse(node.returns)}"
        except Exception:
            pass
    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    return f"{prefix} {node.name}({', '.join(args_list)}){ret}"


def _extract_globals_and_imports(tree: ast.Module, project_dir: Path | None = None) -> tuple[list[str], list[str]]:
    local_imports: list[str] = []
    constants: list[str] = []
    local_stems = {p.stem for p in project_dir.glob("*.py")} if project_dir and project_dir.exists() else set()

    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name.split(".")[0]
                if not local_stems or mod in local_stems:
                    local_imports.append(mod)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mod = node.module.split(".")[0]
            if node.level > 0 or not local_stems or mod in local_stems:
                local_imports.append(mod)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.isupper() and not target.id.startswith("_"):
                    constants.append(target.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id.isupper() and not node.target.id.startswith("_"):
                constants.append(node.target.id)

    seen_imp: list[str] = list(dict.fromkeys(local_imports))
    seen_const: list[str] = list(dict.fromkeys(constants))
    return seen_imp, seen_const


def _parse_py_outline(py_path: Path, project_dir: Path | None = None) -> tuple[str, list[str]]:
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
    local_imports, constants = _extract_globals_and_imports(tree, project_dir)
    if local_imports:
        items.append(f"  imports: {', '.join(local_imports[:12])}")
    if constants:
        items.append(f"  consts: {', '.join(constants[:12])}")

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            end_ln = getattr(node, "end_lineno", node.lineno)
            items.append(f"  class {node.name} [{node.lineno}..{end_ln}]")
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    s_end = getattr(sub, "end_lineno", sub.lineno)
                    items.append(f"    {_format_func_sig(sub)} [{sub.lineno}..{s_end}]")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end_ln = getattr(node, "end_lineno", node.lineno)
            items.append(f"  {_format_func_sig(node)} [{node.lineno}..{end_ln}]")

    return summary, items


def build_project_outline(project_dir: Path, max_chars: int = 12000) -> str:
    lines: list[str] = [f"=== КАРТА МОДУЛЕЙ ({project_dir.name}) ==="]
    for f in sorted(project_dir.rglob("*.py")):
        if any(part in SKIP_DIRS or part.startswith(".") for part in f.relative_to(project_dir).parts):
            continue
        rel = f.relative_to(project_dir).as_posix()
        total_lines = len(f.read_text(encoding="utf-8", errors="ignore").splitlines())
        summary, items = _parse_py_outline(f, project_dir)
        header = f"📄 {rel} ({total_lines} стр.)" + (f" — {summary}" if summary else "")
        lines.append(header)
        lines.extend(items[:18])
        if len(items) > 18:
            lines.append(f"  ... ещё {len(items) - 18} элементов")

    result = "\n".join(lines)
    if len(result) > max_chars:
        result = result[:max_chars] + "\n... (оглавление сокращено по лимиту)"
    return result


def _first_doc_line(node: ast.AST, max_len: int = 80) -> str:
    doc = ast.get_docstring(node) or ""
    first = doc.strip().splitlines()[0].strip() if doc.strip() else ""
    return first[:max_len]


def _extract_ast_map(py_path: Path, project_dir: Path | None = None) -> tuple[str, list[str]]:
    try:
        src = py_path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src, filename=str(py_path))
    except Exception as exc:
        return f"SyntaxError: {exc}", []

    mod_doc = _first_doc_line(tree)
    entries: list[str] = []

    local_imports, constants = _extract_globals_and_imports(tree, project_dir)
    if local_imports:
        entries.append(f"  local_imports: {', '.join(local_imports[:12])}")
    if constants:
        entries.append(f"  constants: {', '.join(constants[:12])}")

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            c_end = getattr(node, "end_lineno", node.lineno)
            c_doc = _first_doc_line(node)
            entries.append(f"  class {node.name} [{node.lineno}..{c_end}]" + (f" — {c_doc}" if c_doc else ""))
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    s_end = getattr(sub, "end_lineno", sub.lineno)
                    s_doc = _first_doc_line(sub)
                    entries.append(f"    {_format_func_sig(sub)} [{sub.lineno}..{s_end}]" + (f" — {s_doc}" if s_doc else ""))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            f_end = getattr(node, "end_lineno", node.lineno)
            f_doc = _first_doc_line(node)
            entries.append(f"  {_format_func_sig(node)} [{node.lineno}..{f_end}]" + (f" — {f_doc}" if f_doc else ""))

    return mod_doc, entries


def build_project_guide(project_dir: Path, target_files: list[str] | None = None, max_chars: int = 14000) -> str:
    guide_file = project_dir / "PROJECT_GUIDE.json"
    saved_meta: dict = {}
    if guide_file.exists():
        try:
            raw = json.loads(guide_file.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                saved_meta = raw
        except Exception:
            saved_meta = {}

    focus = {Path(p).name for p in (target_files or [])}
    lines: list[str] = [f"=== PROJECT GUIDE ({project_dir.name}) ==="]

    for f in sorted(project_dir.rglob("*.py")):
        if any(part in SKIP_DIRS or part.startswith(".") for part in f.relative_to(project_dir).parts):
            continue
        rel = f.relative_to(project_dir).as_posix()
        total_lines = len(f.read_text(encoding="utf-8", errors="ignore").splitlines())
        mod_doc, entries = _extract_ast_map(f, project_dir)

        meta = saved_meta.get(rel) or saved_meta.get(f.name) or {}
        if isinstance(meta, str):
            desc = meta
            func_notes = {}
        elif isinstance(meta, dict):
            desc = str(meta.get("description") or meta.get("summary") or "")
            func_notes = meta.get("items") if isinstance(meta.get("items"), dict) else {}
        else:
            desc, func_notes = "", {}

        final_desc = desc or mod_doc
        lines.append(f"• {rel} ({total_lines}L)" + (f": {final_desc}" if final_desc else ""))

        if not focus or rel in focus or f.name in focus:
            for item in entries[:25]:
                note = ""
                for key, val in func_notes.items():
                    if key in item and "—" not in item:
                        note = f" — {val}"
                        break
                lines.append(item + note)
            if len(entries) > 25:
                lines.append(f"  ... +{len(entries) - 25} items")

    out = "\n".join(lines)
    if len(out) > max_chars:
        out = out[:max_chars] + "\n... (guide truncated)"
    return out


def build_architecture_brief(project_dir: Path, stack_str: str = "") -> str:
    """Формирует компактную архитектурную сводку проекта (стек, точки входа, ключевые модули)."""
    if not project_dir.exists() or not project_dir.is_dir():
        return "Архитектура: каталог проекта не найден."

    entry_names = {
        "main.py", "app.py", "run.py", "manage.py", "server.py", "index.py",
        "autopilot.py", "desktop_hub.py", "index.js", "server.js", "main.ts", "Main.java",
    }
    entries: list[str] = []
    key_modules: list[str] = []

    for f in sorted(project_dir.rglob("*")):
        if not f.is_file():
            continue
        rel_parts = f.relative_to(project_dir).parts
        if any(part in SKIP_DIRS or part.startswith(".") for part in rel_parts):
            continue
        rel = f.relative_to(project_dir).as_posix()
        if f.name in entry_names:
            entries.append(rel)
        if f.suffix in {".py", ".js", ".ts", ".java", ".cs", ".go", ".rs"} and len(key_modules) < 12:
            key_modules.append(rel)

    has_guide = (project_dir / "PROJECT_GUIDE.json").exists()
    guide_status = "доступен" if has_guide else "будет создан при анализе"
    lines = [
        f"Архитектурная сводка ({project_dir.name}):",
        f"• Стек: {stack_str or 'не определён'}",
        f"• Точки входа: {', '.join(entries[:6]) if entries else 'не выделены'}",
        f"• Ключевые модули: {', '.join(key_modules) if key_modules else 'нет'}",
        f"• Карта PROJECT_GUIDE.json ({guide_status}) — перед сложными правками запроси карту модулей.",
    ]
    return "\n".join(lines)


def sync_project_guide(project_dir: Path) -> bool:
    if not project_dir.exists() or not project_dir.is_dir():
        return False

    guide_file = project_dir / "PROJECT_GUIDE.json"
    saved_meta: dict = {}
    if guide_file.exists():
        try:
            raw = json.loads(guide_file.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                saved_meta = raw
        except Exception:
            saved_meta = {}

    actual_files: dict[str, Path] = {}
    for f in sorted(project_dir.rglob("*.py")):
        rel_parts = f.relative_to(project_dir).parts
        if any(part in SKIP_DIRS or part.startswith(".") for part in rel_parts):
            continue
        actual_files[f.relative_to(project_dir).as_posix()] = f

    new_meta: dict = {}
    for rel, f in actual_files.items():
        mod_doc, entries = _extract_ast_map(f, project_dir)
        existing = saved_meta.get(rel) or saved_meta.get(f.name)
        if isinstance(existing, str):
            desc = existing
            old_items: dict = {}
        elif isinstance(existing, dict):
            desc = str(existing.get("description") or existing.get("summary") or "")
            old_items = existing.get("items") if isinstance(existing.get("items"), dict) else {}
        else:
            desc, old_items = "", {}

        if not desc:
            desc = mod_doc or f"Модуль {f.name}"

        merged_items: dict = dict(old_items)
        for entry in entries:
            s = entry.strip()
            if s.startswith(("local_imports:", "constants:")):
                continue
            name_part = s.split("[")[0].strip()
            sig_clean = re.sub(r"^(?:async\s+def|def|class)\s+", "", name_part).strip()
            short_name = sig_clean.split("(")[0].strip()
            if not short_name:
                continue
            already = any(k == short_name or k.startswith(short_name + "(") for k in merged_items)
            if not already:
                doc_hint = s.split("—", 1)[1].strip() if "—" in s else ""
                merged_items[sig_clean] = doc_hint

        new_meta[rel] = {
            "description": desc,
            "items": merged_items,
        }

    if new_meta == saved_meta:
        return False

    guide_file.write_text(json.dumps(new_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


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
