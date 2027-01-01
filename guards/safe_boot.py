
# --- SAFE_STDIO_FIX ---
import os as _os, sys as _sys
for _sn in ('stdout', 'stderr'):
    try:
        getattr(_sys, _sn).write(' \b')
        getattr(_sys, _sn).flush()
    except Exception:
        setattr(_sys, _sn, open(_os.devnull, 'w', encoding='utf-8', errors='replace'))
# --- END_SAFE_STDIO_FIX ---
import os
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path

HELPER_DIR = Path(__file__).resolve().parent.parent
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
        print("[INFO] РЎРѕР·РґР°РЅ .env РёР· .env.example", flush=True)

    pin_file = HELPER_DIR / "session_pin.txt"
    if not pin_file.exists() or not pin_file.read_text(encoding="utf-8", errors="replace").strip():
        pin_file.write_text("1234", encoding="utf-8")
        print("[INFO] РЎРѕР·РґР°РЅ РґРµС„РѕР»С‚РЅС‹Р№ session_pin.txt (PIN: 1234)", flush=True)

    current_pin = pin_file.read_text(encoding="utf-8", errors="replace").strip()
    print(f"[INFO] РџР°РЅРµР»СЊ СѓРїСЂР°РІР»РµРЅРёСЏ: http://localhost:8765/panel | PIN: {current_pin}", flush=True)
    return current_pin


def rotate_run_log() -> None:
    run_log = HELPER_DIR / "run.log"
    logs_dir = HELPER_DIR / "logs"
    prev_log = logs_dir / "run_prev.log"
    try:
        logs_dir.mkdir(parents=True, exist_ok=True)
        if run_log.exists():
            os.replace(run_log, prev_log)
    except Exception:
        pass
    try:
        run_log.write_text("", encoding="utf-8")
    except Exception:
        pass


def main() -> int:
    os.chdir(HELPER_DIR)
    if VENV_PYTHON.exists() and Path(sys.executable).resolve() != VENV_PYTHON.resolve():
        res = subprocess.run([str(VENV_PYTHON), str(__file__), *sys.argv[1:]])
        return res.returncode

    rotate_run_log()
    ensure_first_boot_defaults()

    if not TARGET_SCRIPT.exists():
        write_crash_report("РќРµ РЅР°Р№РґРµРЅ desktop_hub.py", f"РџСѓС‚СЊ: {TARGET_SCRIPT}")
        return 1

    try:
        cmd = [sys.executable, str(TARGET_SCRIPT), *sys.argv[1:]]
        proc = subprocess.run(cmd, cwd=str(HELPER_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            err_out = (proc.stderr or "") + "\n" + (proc.stdout or "")
            write_crash_report(f"РЎР±РѕР№ Р·Р°РїСѓСЃРєР° desktop_hub.py (РєРѕРґ {proc.returncode})", err_out or "РџСѓСЃС‚РѕР№ РІС‹РІРѕРґ РѕС€РёР±РєРё")
            return proc.returncode
        return 0
    except Exception:
        write_crash_report("РљСЂРёС‚РёС‡РµСЃРєРѕРµ РёСЃРєР»СЋС‡РµРЅРёРµ РІ safe_boot.py", traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main())


