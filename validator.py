import ast
import re


def clean_markdown(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```[a-zA-Z0-9_+-]*\s*\n", "", text)
    text = re.sub(r"\n```\s*$", "", text)
    return text.strip()


def validate_code(filename: str, code: str, max_lines: int = 150) -> tuple[bool, str]:
    lines = code.splitlines()
    if not lines or not code.strip():
        return False, f"Файл {filename} пустой! Пришли полный рабочий код."

    if len(lines) > max_lines:
        return False, (
            f"Слишком длинно ({len(lines)} строк, лимит {max_lines})! "
            f"Разбей {filename} на 2 файла: вынеси часть в новый модуль через === CREATE: helper.gd === "
            f"и напиши в конце === NEXT: дальше ===, а затем обнови {filename}!"
        )

    if filename.endswith(".py"):
        try:
            ast.parse(code)
        except SyntaxError as e:
            return False, f"Синтаксическая ошибка Python в {filename} (строка {e.lineno}): {e.msg}. Исправь и пришли заново."

    return True, ""
