import sys, traceback
from datetime import datetime
from pathlib import Path

def _log_crash(exc_type, exc_value, exc_tb):
    log_f = Path(__file__).resolve().parent / "crash_log.txt"
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    err = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    with open(log_f, "a", encoding="utf-8") as f:
        f.write(f"\n{'='*60}\n[{ts}] CRASH in {sys.argv[0]}\n{err}\n")
    sys.__excepthook__(exc_type, exc_value, exc_tb)

sys.excepthook = _log_crash
