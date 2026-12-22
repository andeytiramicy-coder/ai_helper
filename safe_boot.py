import os
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path

HELPER_DIR = Path(__file__).resolve().parent
VENV_PYTHON = Path(r"C:\Projects\.venv\Scripts\python.exe")
CRASH_LOG = HELPER_DIR / "boot_crash.log"
TARGET_SCRIPT = HELPER_DIR / "desktop_hub.py"


def open_crash_log_in_explorer(log_path: Path) -> None:
    try:
        if os.name == "nt":
            subprocess.Popen(["explorer.exe", f"/select,{log_path}"])
        else:
            subprocess.Popen(["xdg-open", str(log_path.parent)])
    except Exception:
        pass


def write_crash_report(title: str, details: str) -> None:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report = (
        f"\n{'=' * 60}\n"
        f"[{stamp}] {title}\n"
        f"Python: {sys.executable}\n"
        f"CWD: {os.getcwd()}\n"
        f"{'-' * 60}\n"
        f"{details.strip()}\n"
    )
    with open(CRASH_LOG, "a", encoding="utf-8") as f:
        f.write(report)
    open_crash_log_in_explorer(CRASH_LOG)


def ensure_first_boot_defaults() -> str:
    env_file = HELPER_DIR / ".env"
    env_example = HELPER_DIR / ".env.example"
    if not env_file.exists() and env_example.exists():
        env_file.write_text(env_example.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
        print("[INFO] Создан .env из .env.example", flush=True)

    pin_file = HELPER_DIR / "session_pin.txt"
    if not pin_file.exists() or not pin_file.read_text(encoding="utf-8", errors="replace").strip():
        pin_file.write_text("1234", encoding="utf-8")
        print("[INFO] Создан дефолтный session_pin.txt (PIN: 1234)", flush=True)

    current_pin = pin_file.read_text(encoding="utf-8", errors="replace").strip()
    print(f"[INFO] Панель управления: http://localhost:8765/panel | PIN: {current_pin}", flush=True)
    return current_pin


def main() -> int:
    os.chdir(HELPER_DIR)
    if VENV_PYTHON.exists() and Path(sys.executable).resolve() != VENV_PYTHON.resolve():
        res = subprocess.run([str(VENV_PYTHON), str(__file__), *sys.argv[1:]])
        return res.returncode

    ensure_first_boot_defaults()

    if not TARGET_SCRIPT.exists():
        write_crash_report("Не найден desktop_hub.py", f"Путь: {TARGET_SCRIPT}")
        return 1

    try:
        cmd = [sys.executable, str(TARGET_SCRIPT), *sys.argv[1:]]
        proc = subprocess.run(cmd, cwd=str(HELPER_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            err_out = (proc.stderr or "") + "\n" + (proc.stdout or "")
            write_crash_report(f"Сбой запуска desktop_hub.py (код {proc.returncode})", err_out or "Пустой вывод ошибки")
            return proc.returncode
        return 0
    except Exception:
        write_crash_report("Критическое исключение в safe_boot.py", traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main())
