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
from i18n import t as tr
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


def find_pids_by_port(port: int = 8765) -> list[int]:
    pids: list[int] = []
    my_pid = os.getpid()
    no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        res = subprocess.run(
            ["netstat", "-ano", "-p", "TCP"],
            capture_output=True,
            text=True,
            errors="replace",
            creationflags=no_win,
        )
        suffix = f":{port}"
        for line in (res.stdout or "").splitlines():
            parts = line.split()
            if len(parts) >= 5 and parts[1].endswith(suffix):
                raw_pid = parts[-1].strip()
                if raw_pid.isdigit():
                    pid = int(raw_pid)
                    if pid > 0 and pid != my_pid and pid not in pids:
                        pids.append(pid)
    except Exception:
        pass
    return pids


def kill_port_processes(port: int = 8765) -> int:
    killed = 0
    for pid in find_pids_by_port(port):
        if _kill_pid_tree(pid):
            killed += 1
    return killed


def wait_port_free(port: int = 8765, timeout_sec: float = 5.0) -> bool:
    import socket
    import time

    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        if not find_pids_by_port(port):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.25)
                if s.connect_ex(("127.0.0.1", port)) != 0:
                    return True
        time.sleep(0.2)
    return False


def kill_all_factory_processes(extra_patterns: tuple[str, ...] = ()) -> int:
    cur_pid = os.getpid()
    parent_pid = os.getppid()
    patterns = ("autopilot.py", "task_watcher.py", "remote_bridge.py", "ai_helper", "run_factory.bat") + tuple(extra_patterns)
    targets: set[int] = set()
    for pat in patterns:
        for pid in find_running_pids(pat):
            if pid > 0 and pid not in (cur_pid, parent_pid):
                targets.add(pid)
    killed = 0
    for pid in sorted(targets):
        if _kill_pid_tree(pid):
            killed += 1
    return killed


def stop_all_autopilot_instances(port: int = 8765) -> int:
    killed = 0
    cur_pid = os.getpid()
    try:
        if STATUS_JSON_PATH.exists():
            import json
            data = json.loads(STATUS_JSON_PATH.read_text(encoding="utf-8", errors="ignore") or "{}")
            st_pid = int(data.get("pid") or 0)
            if st_pid > 0 and st_pid != cur_pid and _kill_pid_tree(st_pid):
                killed += 1
    except Exception:
        pass
    killed += kill_all_factory_processes()
    killed += kill_port_processes(port)
    wait_port_free(port, timeout_sec=3.0)
    return killed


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
    stop_all_autopilot_instances(8765)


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
    clear_stop_signal()
    stop_all_autopilot_instances(8765)
    wait_port_free(8765, timeout_sec=4.0)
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


def _detect_project_dir(target_path: Path) -> Path:
    resolved = target_path.resolve()
    root = PROJECTS_ROOT.resolve()
    try:
        rel = resolved.relative_to(root)
        if rel.parts:
            return root / rel.parts[0]
    except ValueError:
        pass
    return resolved if resolved.is_dir() else resolved.parent


def _parse_and_save_crash(proc_name: str, target_path: Path, rc: int | None, lines: list[str]) -> str | None:
    output = "".join(lines)
    has_tb = "Traceback (most recent call last):" in output
    err_lines = [
        ln.strip() for ln in lines
        if re.search(r"(?:Traceback|Exception|Error:|ERROR:|CRITICAL:|FATAL:|SCRIPT ERROR)", ln)
    ]
    if (rc is None or rc == 0) and not has_tb and not err_lines:
        return None

    proj_dir = _detect_project_dir(target_path)
    tb_matches = re.findall(r'File\s+"([^"]+)",\s+line\s+(\d+)', output)
    crash_file = tr("crash.unknown_file", "unknown")
    crash_line = "?"
    if tb_matches:
        proj_matches = [m for m in tb_matches if str(proj_dir).lower() in str(Path(m[0]).resolve()).lower()]
        crash_file, crash_line = proj_matches[-1] if proj_matches else tb_matches[-1]

    summary = ""
    for ln in reversed(lines):
        s = ln.strip()
        if s and not s.startswith("File ") and not s.startswith("^"):
            summary = s
            break
    if not summary and err_lines:
        summary = err_lines[-1]
    if not summary:
        summary = tr("crash.default_reason", "Process exited with code {rc}", rc=rc)

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tail = "".join(lines[-25:]).strip()
    report = (
        f"[{ts}] CRASH REPORT: {proc_name}\n"
        f"{tr('crash.folder', 'Project folder: {proj_dir}', proj_dir=f'{proj_dir.name} ({proj_dir})')}\n"
        f"Exit code: {rc}\n"
        f"{tr('crash.file', 'Broken file: {file_val}', file_val=crash_file)} | {tr('crash.line', 'Line: {line_val}', line_val=crash_line)}\n"
        f"{tr('crash.reason', 'Reason: {reason_val}', reason_val=summary)}\n"
        f"--- Output tail ---\n{tail}\n"
        f"{'=' * 60}\n"
    )
    try:
        crash_log = proj_dir / "crash_log.txt"
        with open(crash_log, "a", encoding="utf-8") as cf:
            cf.write(report)
    except Exception:
        pass
    return report


def _invoke_exit_callback(on_exit: Callable, rc: int | None, crash_report: str | None) -> None:
    try:
        on_exit(rc, crash_report)
    except TypeError:
        on_exit(rc)


def launch_godot_project(proj: str, on_log: Callable[[str], None], on_exit: Callable) -> subprocess.Popen | None:
    p_dir = PROJECTS_ROOT / proj
    exe = find_godot_exe(p_dir)
    if not exe:
        on_log(f"❌ {tr('dlg.no_script_msg', 'Not found: {sp}', sp=f'Godot*.exe ({proj})')}\n")
        return None
    proc = subprocess.Popen([exe, "--path", str(p_dir)], cwd=str(p_dir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    def _reader() -> None:
        captured: list[str] = []
        if proc.stdout:
            for line in proc.stdout:
                captured.append(line)
                on_log(line)
        proc.wait()
        rc = proc.returncode
        crash_report = _parse_and_save_crash(f"Godot:{proj}", p_dir, rc, captured)
        _invoke_exit_callback(on_exit, rc, crash_report)
    threading.Thread(target=_reader, daemon=True).start()
    return proc


def spawn_logged_process(name: str, script_path: Path, log_name: str, on_line: Callable[[str], None], on_exit: Callable) -> subprocess.Popen:
    if script_path.parent == HELPER_DIR or script_path.name in ("autopilot.py", "task_watcher.py", "remote_bridge.py"):
        stop_external_process(script_path.name)
        if script_path.name == "autopilot.py":
            kill_port_processes(8765)
            wait_port_free(8765, timeout_sec=2.0)
    log_file = script_path.parent / log_name
    run_log_file = HELPER_DIR / "run.log"
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    si = subprocess.STARTUPINFO() if os.name == "nt" else None
    if si is not None:
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
    proc = subprocess.Popen(
        [sys.executable, "-u", str(script_path)],
        cwd=str(script_path.parent),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        startupinfo=si,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        env=env,
    )
    def _reader() -> None:
        captured: list[str] = []
        with open(log_file, "a", encoding="utf-8") as lf, open(run_log_file, "a", encoding="utf-8") as rlf:
            if proc.stdout:
                for line in proc.stdout:
                    captured.append(line)
                    lf.write(line); lf.flush()
                    if script_path.parent == HELPER_DIR and log_name != "run.log":
                        rlf.write(line); rlf.flush()
                    on_line(line)
        proc.wait()
        rc = proc.returncode
        crash_report = _parse_and_save_crash(name, script_path, rc, captured)
        _invoke_exit_callback(on_exit, rc, crash_report)
    threading.Thread(target=_reader, daemon=True).start()
    return proc
