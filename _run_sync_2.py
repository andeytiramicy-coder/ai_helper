import contextlib
import threading
import _apply_all_12_repos

def _worker() -> None:
    with open("sync_12.log", "w", encoding="utf-8") as log_file:
        with contextlib.redirect_stdout(log_file), contextlib.redirect_stderr(log_file):
            try:
                _apply_all_12_repos.main()
            except Exception as exc:
                print(f"ERROR: {exc}")

threading.Thread(target=_worker, daemon=False).start()
