import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def write_crash_details(source_label: str, err_text: str) -> None:
    ts_full = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ts_short = datetime.now().strftime("%H:%M:%S")
    try:
        log_f = BASE_DIR / "crash_log.txt"
        with open(log_f, "a", encoding="utf-8") as f:
            f.write(f"\n{'=' * 60}\n[{ts_full}] CRASH in {source_label}\n{err_text}\n")
    except Exception:
        pass
    try:
        run_f = BASE_DIR / "run.log"
        first_err = next((ln.strip() for ln in reversed(err_text.splitlines()) if ln.strip()), "Unknown error")
        with open(run_f, "a", encoding="utf-8") as rf:
            rf.write(f"[{ts_short}] 💥 CRASH ({Path(source_label).name}): {first_err}\n{err_text.rstrip()}\n")
    except Exception:
        pass


def _log_crash(exc_type, exc_value, exc_tb):
    if issubclass(exc_type, KeyboardInterrupt):
        return
    err = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    write_crash_details(sys.argv[0] or "main", err)
    try:
        if sys.stderr is not None:
            sys.__excepthook__(exc_type, exc_value, exc_tb)
    except Exception:
        pass


def _log_thread_crash(args: threading.ExceptHookArgs) -> None:
    if args.exc_type and issubclass(args.exc_type, SystemExit):
        return
    tname = args.thread.name if args.thread else "unknown-thread"
    err = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
    write_crash_details(f"{sys.argv[0]} [thread:{tname}]", err)


sys.excepthook = _log_crash
threading.excepthook = _log_thread_crash