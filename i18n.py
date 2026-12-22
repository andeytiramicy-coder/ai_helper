import json
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "watcher_config.json"
DEFAULT_LANG = "RU"
SUPPORTED_LANGS = ("RU", "EN")

TRANSLATIONS: dict[str, dict[str, str]] = {
    "app_title": {"RU": "AI CONTROL CENTER", "EN": "AI CONTROL CENTER"},
    "push_all": {"RU": "🚀 Запушить ВСЁ", "EN": "🚀 Push ALL"},
    "excel_tracker": {"RU": "📊 Excel-трекер", "EN": "📊 Excel Tracker"},
    "ai_prompt": {"RU": "🧠 Промпт для ИИ", "EN": "🧠 AI Prompt"},
    "projects_plugins": {"RU": "Проекты / Плагины", "EN": "Projects / Plugins"},
    "factory_title": {"RU": "⚡ AI FACTORY", "EN": "⚡ AI FACTORY"},
    "state_stopped": {"RU": "⚪ ОСТАНОВЛЕН", "EN": "⚪ STOPPED"},
    "state_paused": {"RU": "⏸ ПАУЗА", "EN": "⏸ PAUSED"},
    "state_working": {"RU": "⚡ РАБОТАЕТ", "EN": "⚡ WORKING"},
    "state_ready": {"RU": "🟢 ГОТОВ", "EN": "🟢 READY"},
    "project_prefix": {"RU": "Проект", "EN": "Project"},
    "tasks_prefix": {"RU": "Задач", "EN": "Tasks"},
    "queue_free": {"RU": "Очередь свободна", "EN": "Queue is empty"},
    "btn_start": {"RU": "▶ Запустить", "EN": "▶ Start"},
    "btn_stop": {"RU": "⏹ Стоп", "EN": "⏹ Stop"},
    "btn_launch": {"RU": "🚀 Запустить", "EN": "🚀 Launch"},
    "btn_restart": {"RU": "🔄 Рестарт", "EN": "🔄 Restart"},
    "btn_add_task": {"RU": "➕ Задача", "EN": "➕ Add Task"},
    "btn_gh_allowed": {"RU": "✅ В GitHub", "EN": "✅ In GitHub"},
    "btn_gh_denied": {"RU": "🚫 Не в GitHub", "EN": "🚫 Excluded from GitHub"},
    "btn_push_git": {"RU": "✨ Оформить и Push", "EN": "✨ Format & Push"},
    "btn_stress_test": {"RU": "🧪 Затестить", "EN": "🧪 Stress Test"},
    "btn_build_jar": {"RU": "🔨 Собрать JAR", "EN": "🔨 Build JAR"},
    "btn_build_zip": {"RU": "🗜 Собрать архив", "EN": "🗜 Build Archive"},
    "btn_build_all_jars": {"RU": "📦 Собрать ВСЕ JAR", "EN": "📦 Build ALL JARs"},
    "btn_jar_log": {"RU": "📄 Лог JAR", "EN": "📄 JAR Log"},
    "btn_folder": {"RU": "📂 Папка", "EN": "📂 Folder"},
    "scope_all": {"RU": "🌐 Все задачи", "EN": "🌐 All Tasks"},
    "scope_only": {"RU": "📁 Только проект", "EN": "📁 Current Project"},
    "filter_all": {"RU": "Все", "EN": "All"},
    "filter_queued": {"RU": "⏳ В очереди", "EN": "⏳ Queued"},
    "filter_done": {"RU": "✅ Готово", "EN": "✅ Done"},
    "filter_error": {"RU": "❌ Ошибка", "EN": "❌ Error"},
    "btn_refresh": {"RU": "🔃 Обновить", "EN": "🔃 Refresh"},
    "col_id": {"RU": "ID", "EN": "ID"},
    "col_status": {"RU": "Статус", "EN": "Status"},
    "col_task": {"RU": "Задача", "EN": "Task"},
    "col_time": {"RU": "Время", "EN": "Time"},
    "col_err": {"RU": "Ошибка / Лог", "EN": "Error / Log"},
    "menu_retry": {"RU": "🔄 Повторить задачу", "EN": "🔄 Retry Task"},
    "menu_delete": {"RU": "🗑 Удалить задачу", "EN": "🗑 Delete Task"},
    "menu_copy": {"RU": "📋 Копировать текст задачи", "EN": "📋 Copy Task Text"},
    "terminal_hint": {"RU": "Терминал проекта и живой лог (Ctrl+C/V, ↑/↓ история):", "EN": "Project terminal & live log (Ctrl+C/V, ↑/↓ history):"},
    "btn_clear": {"RU": "🧹 Очистить", "EN": "🧹 Clear"},
    "btn_copy_log": {"RU": "📋 Копировать лог", "EN": "📋 Copy Log"},
    "stat_done": {"RU": "✅ Готово", "EN": "✅ Done"},
    "stat_queued": {"RU": "⏳ В очереди", "EN": "⏳ Queued"},
    "stat_errors": {"RU": "❌ Ошибок", "EN": "❌ Errors"},
    "status_in_progress": {"RU": "⚡ В РАБОТЕ", "EN": "⚡ IN PROGRESS"},
    "lang_toggle": {"RU": "🌐 RU", "EN": "🌐 EN"},
}


def _read_config() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_config(data: dict) -> None:
    try:
        CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception:
        pass


def get_lang() -> str:
    lang = str(_read_config().get("language", DEFAULT_LANG)).strip().upper()
    return lang if lang in SUPPORTED_LANGS else DEFAULT_LANG


def set_lang(lang: str) -> str:
    norm = str(lang).strip().upper()
    if norm not in SUPPORTED_LANGS:
        norm = DEFAULT_LANG
    cfg = _read_config()
    cfg["language"] = norm
    _write_config(cfg)
    return norm


def toggle_lang() -> str:
    current = get_lang()
    next_lang = "EN" if current == "RU" else "RU"
    return set_lang(next_lang)


def t(key: str, default: str | None = None) -> str:
    lang = get_lang()
    entry = TRANSLATIONS.get(key)
    if not entry:
        return default if default is not None else key
    return entry.get(lang) or entry.get(DEFAULT_LANG) or default or key