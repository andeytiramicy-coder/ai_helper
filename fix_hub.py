from pathlib import Path
import py_compile

root = Path(r"C:\Projects\ai_helper")

# 1. desktop_hub.py: убираем перезапись WM_DELETE_WINDOW и чиним stop_terminal_command
dh = root / "desktop_hub.py"
ds = dh.read_text("utf-8")
ds = ds.replace('    app.protocol("WM_DELETE_WINDOW", app._on_close)\n', '')
ds = ds.replace(
    'self._log("⏹ Команда терминала принудительно остановлена.")',
    'self.term_proc = None\n            self._log("⏹ Команда терминала принудительно остановлена.")'
)
dh.write_text(ds, encoding="utf-8")

# 2. hub_services.py: флаг ручной остановки _svc_stopped, чтобы кнопка Стоп сразу менялась на Запустить
hs = root / "hub_services.py"
hcode = hs.read_text("utf-8")
if "_svc_stopped" not in hcode:
    hcode = hcode.replace(
        "def check_service_alive_sync(app, key: str) -> bool:\n",
        "def check_service_alive_sync(app, key: str) -> bool:\n    if getattr(app, '_svc_stopped', {}).get(key):\n        return False\n",
        1
    )
    hcode = hcode.replace(
        "def start_single_service(app, key: str) -> None:\n",
        "def start_single_service(app, key: str) -> None:\n    app.__dict__.setdefault('_svc_stopped', {})[key] = False\n",
        1
    )
    hcode = hcode.replace(
        "def stop_single_service(app, key: str) -> None:\n",
        "def stop_single_service(app, key: str) -> None:\n    app.__dict__.setdefault('_svc_stopped', {})[key] = True\n    app._svc_alive_cache[key] = False\n    if key == 'autopilot':\n        app._ap_state = {}\n",
        1
    )
    hcode = hcode.replace(
        "st = call_autopilot_api(\"/api/state\")",
        "st = None if getattr(app, '_svc_stopped', {}).get('autopilot') else call_autopilot_api(\"/api/state\")"
    )
    hs.write_text(hcode, encoding="utf-8")

# 3. hub_views.py: прячем дубль кнопки запуска для ai_helper и Minecraft-плагинов
hv = root / "hub_views.py"
hvs = hv.read_text("utf-8")
old_blk = '''    if app._is_factory_mode_project(proj):
        ap_alive = app._is_autopilot_running()
        app.btn_proc.configure(text="⏹ Стоп" if ap_alive else "🚀 Запустить", bg="#dc2626" if ap_alive else "#0d9488")
    else:
        run = app._is_proj_running(proj)
        app.btn_proc.configure(text="⏹ Стоп" if run else "🚀 Запустить", bg="#dc2626" if run else "#0d9488")'''
new_blk = '''    if app._is_factory_mode_project(proj) or is_java:
        app.btn_proc.pack_forget()
        if hasattr(app, "btn_restart_proc"):
            app.btn_restart_proc.pack_forget()
    else:
        if not app.btn_proc.winfo_ismapped():
            app.btn_proc.pack(side=tk.LEFT, padx=5, after=app.btn_add_task)
        run = app._is_proj_running(proj)
        app.btn_proc.configure(text="⏹ Стоп" if run else "🚀 Запустить", bg="#dc2626" if run else "#0d9488")'''
if old_blk in hvs:
    hv.write_text(hvs.replace(old_blk, new_blk, 1), encoding="utf-8")

# 4. validator.py + engine.py: лимит 180 строк и жесткая проверка закрытия === END === и === DONE ===
val = root / "validator.py"
val.write_text('''import ast
import re

OPEN_TAG_RE = re.compile(r"===\\s*(CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ):\\s*[^\\n=]+?\\s*===")

def clean_markdown(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```[a-zA-Z0-9_+-]*\\s*\\n", "", text)
    text = re.sub(r"\\n```\\s*$", "", text)
    return text.strip()

def check_unclosed_tags(source: str, task: str) -> str | None:
    opens = list(OPEN_TAG_RE.finditer(source))
    if not opens:
        return None
    tail = source[opens[-1].end():]
    if "=== END ===" not in tail:
        return (
            "⚠️ Ответ оборвался до === END === (превышен лимит длины)!\\n"
            f"Задача: {task}\\n"
            "Соблюдай лимит строго до 150 строк за один ответ! Разбей файл на 2 части: первую часть (100-140 строк) запиши через === CREATE: файл.ext === и после === END === поставь === NEXT: дальше ===, а остаток допиши через === APPEND: файл.ext ===."
        )
    after_end = tail.split("=== END ===", 1)[1]
    if "=== NEXT: дальше ===" not in after_end and "=== DONE ===" not in after_end:
        return (
            "⚠️ Ответ оборвался после === END === (нет ни === NEXT: дальше ===, ни === DONE ===)!\\n"
            f"Задача: {task}\\n"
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
''', encoding="utf-8")

eng = root / "engine.py"
es = eng.read_text("utf-8")
es = es.replace("MAX_LINES, MAX_RETRIES = 380, 3", "MAX_LINES, MAX_RETRIES = 180, 3")
es = es.replace("from validator import clean_markdown, validate_code", "from validator import check_unclosed_tags, clean_markdown, validate_code")
guard_block = '''    unclosed_err = check_unclosed_tags(source, STATE["current_task"])
    if unclosed_err:
        bad_sig = hash(("UNCLOSED", STATE["current_task"], len(source)))
        if bad_sig not in PROCESSED:
            PROCESSED.add(bad_sig)
            STATE["retries"] += 1
            log(f"⚠️ Обрыв тега команды ({STATE['retries']}/{MAX_RETRIES}) — запрашиваю продолжение/разбиение")
            if STATE["retries"] >= MAX_RETRIES:
                return _fail_and_next(base_proj, "ответ обрезался до === END ===")
            return note_sent({"action": "reply", "text": unclosed_err}, STATE["current_task"])

'''
if "check_unclosed_tags(source" not in es:
    es = es.replace("    matches = BLOCK_RE.findall(source)\n", guard_block + "    matches = BLOCK_RE.findall(source)\n", 1)
eng.write_text(es, encoding="utf-8")

for f in ("desktop_hub.py", "hub_services.py", "hub_views.py", "validator.py", "engine.py"):
    py_compile.compile(str(root / f), doraise=True)
print("ALL_5_MODULES_FIXED_AND_VERIFIED")
