import ast
import re

OPEN_TAG_RE = re.compile(r"===\s*(CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ):\s*[^\n=]+?\s*===")

def clean_markdown(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```[a-zA-Z0-9_+-]*\s*\n", "", text)
    text = re.sub(r"\n```\s*$", "", text)
    return text.strip()

def check_unclosed_tags(source: str, task: str) -> str | None:
    opens = list(OPEN_TAG_RE.finditer(source))
    if not opens:
        return None
    tail = source[opens[-1].end():]
    if "=== END ===" not in tail:
        return (
            "⚠️ Ответ оборвался до === END === (превышен лимит длины)!\n"
            f"Задача: {task}\n"
            "Соблюдай лимит строго до 150 строк за один ответ! Разбей файл на 2 части: первую часть (100-140 строк) запиши через === CREATE: файл.ext === и после === END === поставь === NEXT: дальше ===, а остаток допиши через === APPEND: файл.ext ===."
        )
    after_end = tail.split("=== END ===", 1)[1]
    if "=== NEXT: дальше ===" not in after_end and "=== DONE ===" not in after_end:
        return (
            "⚠️ Ответ оборвался после === END === (нет ни === NEXT: дальше ===, ни === DONE ===)!\n"
            f"Задача: {task}\n"
            "Если файл не дописан — допиши остаток через === APPEND: файл.ext === с === DONE === в конце. Если записан полностью — повтори коротко с === DONE ===."
        )
    return None

def validate_code(filename: str, code: str, max_lines: int = 180) -> tuple[bool, str]:
    lines = code.splitlines()
    if not lines or not code.strip():
        return False, f"Файл {filename} пустой! Пришли полный рабочий код."
    if len(lines) > max_lines:
        return False, (
            f"Слишком длинно ({len(lines)} строк, лимит {max_lines})! "
            f"Разбей {filename} на 2 части: запиши первые 120-140 строк через === CREATE: {filename} === "
            f"и поставь после === END === тег === NEXT: дальше ===, а остаток допиши через === APPEND: {filename} ===!"
        )
    if filename.endswith(".py"):
        try:
            ast.parse(code)
        except SyntaxError as e:
            return False, f"Синтаксическая ошибка Python в {filename} (строка {e.lineno}): {e.msg}. Исправь и пришли заново."
    return True, ""
