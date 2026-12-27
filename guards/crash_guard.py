import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path

import re
import threading as _thr
import urllib.request

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECTS_ROOT = Path(r"C:\Projects")


def _extract_project_and_location(source_label: str, err_text: str) -> tuple[str, str, str]:
    proj_name = "ai_helper"
    file_rel = Path(source_label).name or "unknown.py"
    line_no = "?"
    tb_matches = re.findall(r'File\s+"([^"]+)",\s+line\s+(\d+)', err_text)
    for raw_path, ln in reversed(tb_matches):
        p = Path(raw_path)
        try:
            rel_to_root = p.resolve().relative_to(PROJECTS_ROOT.resolve())
            parts = rel_to_root.parts
            if len(parts) >= 2 and parts[0] not in (".venv", "venv"):
                proj_name = parts[0]
                file_rel = Path(*parts[1:]).as_posix()
                line_no = ln
                break
        except Exception:
            continue
    first_err = next((ln.strip() for ln in reversed(err_text.splitlines()) if ln.strip()), "Unknown error")
    return proj_name, file_rel, f"{line_no} — {first_err[:180]}"


def _enqueue_crash_autofix(source_label: str, err_text: str) -> None:
    try:
        proj_name, file_rel, err_summary = _extract_project_and_location(source_label, err_text)
        tasks_file = BASE_DIR / "tasks.txt"
        task_line = f"Проект: {proj_name} | Исправь необработанное исключение в {file_rel}:{err_summary}"
        existing = tasks_file.read_text("utf-8", errors="ignore").splitlines() if tasks_file.exists() else []
        norm_new = re.sub(r"\s+", " ", task_line).strip().lower()
        if any(norm_new in re.sub(r"\s+", " ", ln).strip().lower() for ln in existing):
            return
        with open(tasks_file, "a", encoding="utf-8") as tf:
            tf.write(("\n" if existing and existing[-1].strip() else "") + task_line + "\n")

        def _wake() -> None:
            try:
                req = urllib.request.Request(
                    "http://127.0.0",
                    data=b"{}",
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=2)
            except Exception:
                pass

        _thr.Thread(target=_wake, daemon=True).start()
    except Exception:
        pass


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
    _enqueue_crash_autofix(source_label, err_text)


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