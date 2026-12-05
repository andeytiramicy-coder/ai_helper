import ast
import re

STUB_PATTERNS = [
    r"#\s*\.\.\.\s*(остальной|весь|предыдущий)\s+код",
    r"//\s*\.\.\.\s*(остальной|весь|предыдущий)\s+код",
    r"\.\.\.\s*#\s*rest of code",
]


def clean_markdown(raw_code: str) -> str:
    """Убирает обёртку ```python ... ``` если нейросеть её добавила."""
    return re.sub(r"^```[a-zA-Z0-9_-]*\n|```$", "", raw_code.strip()).strip()


def validate_code(rel_path: str, code: str, max_lines: int = 150) -> tuple[bool, str]:
    """Проверяет код перед записью. Возвращает (успех, текст_ошибки_для_ИИ)."""
    lines = code.splitlines()
    if not lines:
        return False, f"Файл {rel_path} пустой! Пришли полный рабочий код."

    if max_lines > 0 and len(lines) > max_lines:
        return (
            False,
            f"Слишком длинно ({len(lines)} строк, лимит {max_lines})! "
            f"Вынеси часть логики из {rel_path} в новый отдельный модуль (до {max_lines} строк) и пришли заново.",
        )

    for pat in STUB_PATTERNS:
        if re.search(pat, code, re.IGNORECASE):
            return (
                False,
                f"В {rel_path} найдена заглушка вместо кода! "
                "Напиши код полностью без сокращений и пришли блок заново.",
            )

    if rel_path.endswith(".py"):
        try:
            ast.parse(code)
        except SyntaxError as err:
            return (
                False,
                f"Синтаксическая ошибка в {rel_path} на строке {err.lineno}: {err.msg}. "
                "Исправь ошибку и пришли файл заново.",
            )

    return True, ""
