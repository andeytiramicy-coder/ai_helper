import os
import re
import shutil
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable

from hub_builders import build_project_archive, build_twilight_jar, find_archiver
from tracker_excel import PROJECTS_ROOT

HELPER_DIR = Path(__file__).resolve().parent
STOP_FLAG_PATH = HELPER_DIR / "STOP.flag"
STATUS_JSON_PATH = HELPER_DIR / "watcher_status.json"


def find_running_pids(pattern: str) -> list[int]:
    if not pattern:
        return []
    safe_pat = pattern.replace("'", "''")
    ps_cmd = (
        f"Get-CimInstance Win32_Process | "
        f"Where-Object {{ $_.ProcessId -ne $PID -and $_.CommandLine -like '*{safe_pat}*' }} | "
        f"Select-Object -ExpandProperty ProcessId"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True, errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        pids: list[int] = []
        my_pid = os.getpid()
        for line in (res.stdout or "").splitlines():
            line = line.strip()
            if line.isdigit():
                pid = int(line)
                if pid != my_pid and pid not in pids:
                    pids.append(pid)
        return pids
    except Exception:
        return []


def _kill_pid_tree(pid: int) -> bool:
    if pid <= 0 or pid == os.getpid():
        return False
    try:
        res = subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            capture_output=True,
            text=True, errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return res.returncode == 0
    except Exception:
        return False


def trigger_stop_signal() -> None:
    try:
        STOP_FLAG_PATH.write_text(f"STOP {datetime.now().isoformat()}", encoding="utf-8")
    except Exception:
        pass
    no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        subprocess.run(["taskkill", "/F", "/T", "/IM", "devtunnel.exe"], capture_output=True, creationflags=no_win)
    except Exception:
        pass
    pf = HELPER_DIR / "tunnel.pid"
    if pf.exists():
        try:
            raw = pf.read_text("utf-8", errors="ignore").strip()
            if raw.isdigit():
                _kill_pid_tree(int(raw))
            pf.unlink()
        except Exception:
            pass
    try:
        if STATUS_JSON_PATH.exists():
            import json
            data = json.loads(STATUS_JSON_PATH.read_text(encoding="utf-8", errors="ignore") or "{}")
            _kill_pid_tree(int(data.get("pid") or 0))
    except Exception:
        pass
    for pat in ("run_factory.bat", "autopilot.py", "task_watcher.py", "remote_bridge.py"):
        for pid in find_running_pids(pat):
            _kill_pid_tree(pid)


def clear_stop_signal() -> None:
    try:
        if STOP_FLAG_PATH.exists():
            STOP_FLAG_PATH.unlink()
    except Exception:
        pass


def stop_external_process(pattern: str) -> int:
    stopped = 0
    for pid in find_running_pids(pattern):
        if _kill_pid_tree(pid):
            stopped += 1
    return stopped


def restart_ai_helper() -> None:
    for script in ("autopilot.py", "task_watcher.py", "remote_bridge.py"):
        stop_external_process(script)
    bat = HELPER_DIR / "Start_AI_Control_Center.bat"
    if bat.exists():
        subprocess.Popen(
            ["cmd.exe", "/c", str(bat)],
            cwd=str(HELPER_DIR),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    else:
        subprocess.Popen([sys.executable, str(HELPER_DIR / "desktop_hub.py")], cwd=str(HELPER_DIR))
    os._exit(0)


def find_godot_exe(proj_dir: Path) -> str | None:
    for cand in ("godot", "godot4", "Godot_v4"):
        w = shutil.which(cand)
        if w and Path(w).exists():
            return str(w)
    for fname in ("_godot_paths.txt", "_godot_dir.txt", "_run.bat"):
        f = proj_dir / fname
        if f.exists():
            txt = f.read_bytes().replace(b"\x00", b"").decode("utf-8", errors="ignore")
            for m in re.findall(r'[A-Za-z]:[\\/][^"\'\r\n]+?\.exe', txt, re.I):
                if "godot" in m.lower() and Path(m).exists():
                    return str(Path(m))
    return None


def launch_godot_project(proj: str, on_log: Callable[[str], None], on_exit: Callable[[int | None], None]) -> subprocess.Popen | None:
    p_dir = PROJECTS_ROOT / proj
    exe = find_godot_exe(p_dir)
    if not exe:
        on_log(f"❌ Godot*.exe не найден для {proj}.\n")
        return None
    proc = subprocess.Popen([exe, "--path", str(p_dir)], cwd=str(p_dir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    def _reader() -> None:
        if proc.stdout:
            for line in proc.stdout:
                on_log(line)
        on_exit(proc.poll())
    threading.Thread(target=_reader, daemon=True).start()
    return proc


def spawn_logged_process(name: str, script_path: Path, log_name: str, on_line: Callable[[str], None], on_exit: Callable[[int | None], None]) -> subprocess.Popen:
    log_file = script_path.parent / log_name
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.Popen([sys.executable, "-u", str(script_path)], cwd=str(script_path.parent), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), env=env)
    def _reader() -> None:
        with open(log_file, "a", encoding="utf-8") as lf:
            if proc.stdout:
                for line in proc.stdout:
                    lf.write(line); lf.flush(); on_line(line)
        on_exit(proc.poll())
    threading.Thread(target=_reader, daemon=True).start()
    return proc
