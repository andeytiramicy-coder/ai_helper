import shutil
from pathlib import Path


def collect_project_code(project_path: Path, exts_str: str, ignore_str: str) -> tuple[str, int]:
    allowed_exts = {e.strip().lower() for e in exts_str.split(",") if e.strip()}
    ignored_names = {i.strip() for i in ignore_str.split(",") if i.strip()}

    chunks = []
    file_count = 0

    for path in project_path.rglob("*"):
        if not path.is_file():
            continue
        if any(part in ignored_names for part in path.relative_to(project_path).parts):
            continue
        if path.suffix.lower() not in allowed_exts:
            continue

        try:
            content = path.read_text(encoding="utf-8")
            rel_path = path.relative_to(project_path).as_posix()
            chunks.append(f"=== FILE: {rel_path} ===\n{content}\n")
            file_count += 1
        except Exception:
            pass

    return "\n".join(chunks), file_count


def apply_edits_to_disk(project_path: Path, edits: list) -> tuple[int, list[str]]:
    applied = 0
    errors = []

    for edit in edits:
        target = project_path / edit.file_path

        if not edit.search_block.strip():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(edit.replace_block, encoding="utf-8")
            applied += 1
            continue

        if not target.exists():
            errors.append(f"Файл не найден: {edit.file_path}")
            continue

        content = target.read_text(encoding="utf-8")
        if edit.search_block not in content:
            errors.append(f"Фрагмент не найден в {edit.file_path}")
            continue

        shutil.copy2(target, target.with_suffix(target.suffix + ".bak"))
        target.write_text(content.replace(edit.search_block, edit.replace_block, 1), encoding="utf-8")
        applied += 1

    return applied, errors
