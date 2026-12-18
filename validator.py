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
            "⚠️ Ответ оборвался до === END === (слишком длинный ответ, не записано)!\n"
            f"Задача: {task}\n"
            "Переделывай! Разбей файл на куски строго по 100–140 строк: "
            "первую часть через === CREATE: файл.ext === + === END === + === NEXT: дальше ===, "
            "остаток через === APPEND: файл.ext === + === END === + === DONE === (или делай точечный === PATCH ===)."
        )
    after_end = tail.split("=== END ===", 1)[1]
    if "=== NEXT: дальше ===" not in after_end and "=== DONE ===" not in after_end:
        return (
            "⚠️ После === END === нет завершающего тега (=== NEXT: дальше === или === DONE ===)!\n"
            f"Задача: {task}\n"
            "Повтори команду с === END === и обязательным тегом === DONE === (или === NEXT: дальше ===) в конце."
        )
    return None

def validate_code(filename: str, code: str, max_lines: int = 450, check_ast: bool = True) -> tuple[bool, str]:
    lines = code.splitlines()
    if not lines or not code.strip():
        return False, f"Файл {filename} пустой! Пришли рабочий код."
    if len(lines) > max_lines:
        return False, (
            f"Слишком много строк ({len(lines)} строк, лимит {max_lines})! Файл НЕ сохранён.\n"
            f"Переделывай: разбей {filename} на куски по 100–140 строк (первый кусок через === CREATE: {filename} === "
            f"с === NEXT: дальше ===, остаток через === APPEND: {filename} === с === DONE ===) или используй точечный === PATCH: {filename} ===."
        )
    if check_ast and filename.endswith(".py"):
        try:
            ast.parse(code)
        except SyntaxError as e:
            return False, f"Синтаксическая ошибка Python в {filename} (строка {e.lineno}): {e.msg}. Исправь и пришли заново."
    return True, ""
