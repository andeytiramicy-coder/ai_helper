import sys
from pathlib import Path

HELPER_DIR = Path(__file__).resolve().parent.parent


def check_environment(app=None) -> dict:
    issues: list[str] = []
    if ".venv" not in sys.executable.lower():
        issues.append(f"Запуск не из .venv: {sys.executable}")
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        issues.append("Не установлен openpyxl")
    stop_flag = HELPER_DIR / "STOP.flag"
    if stop_flag.exists():
        issues.append("Обнаружен STOP.flag (очередь на паузе)")
    if app and hasattr(app, "_log"):
        if issues:
            app._log("⚠️ [system_health] Предупреждения: " + "; ".join(issues))
        else:
            app._log("✅ [system_health] Окружение проверено: .venv и модули в норме.")
    return {"ok": len(issues) == 0, "issues": issues}


def register(kernel, app=None) -> None:
    kernel.on("app_started", lambda: check_environment(app), plugin_name="system_health")
    check_environment(app)
