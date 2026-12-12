import os
import shutil
import subprocess
import sys
import threading
import re
from datetime import datetime
from pathlib import Path
from typing import Callable

from git_export import build_project_zip
from tracker_excel import PROJECTS_ROOT, record_task_event, sync_all_history

HELPER_DIR = Path(__file__).resolve().parent
ARCHIVES_DIR = PROJECTS_ROOT / "ready_archives"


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
            text=True,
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


STOP_FLAG_PATH = HELPER_DIR / "STOP.flag"
STATUS_JSON_PATH = HELPER_DIR / "watcher_status.json"


def trigger_stop_signal() -> None:
    try:
        STOP_FLAG_PATH.write_text(f"STOP {datetime.now().isoformat()}", encoding="utf-8")
    except Exception:
        pass
    try:
        if STATUS_JSON_PATH.exists():
            import json
            data = json.loads(STATUS_JSON_PATH.read_text(encoding="utf-8", errors="ignore") or "{}")
            pid = int(data.get("pid") or 0)
            if pid > 0 and pid != os.getpid():
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(pid)],
                    capture_output=True,
                    text=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
    except Exception:
        pass


def clear_stop_signal() -> None:
    try:
        if STOP_FLAG_PATH.exists():
            STOP_FLAG_PATH.unlink()
    except Exception:
        pass


def stop_external_process(pattern: str) -> int:
    trigger_stop_signal()
    pids = find_running_pids(pattern)
    stopped = 0
    for pid in pids:
        try:
            res = subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                capture_output=True,
                text=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if res.returncode == 0:
                stopped += 1
        except Exception:
            pass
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
        subprocess.Popen(
            [sys.executable, str(HELPER_DIR / "desktop_hub.py")],
            cwd=str(HELPER_DIR),
        )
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
    home = Path.home()
    roots = [
        Path(r"C:\Godot"),
        Path(r"C:\Program Files\Godot"),
        PROJECTS_ROOT,
        home / "Desktop",
        home / "Downloads",
        home / "scoop" / "apps" / "godot",
    ]
    found: list[Path] = []
    for root in roots:
        if not root.exists():
            continue
        for exe in root.glob("*Godot*.exe"):
            if exe.is_file() and "console" not in exe.name.lower():
                found.append(exe)
        for sub in root.iterdir():
            if sub.is_dir() and "godot" in sub.name.lower():
                for exe in sub.glob("*Godot*.exe"):
                    if exe.is_file() and "console" not in exe.name.lower():
                        found.append(exe)
    if found:
        return str(sorted(found, key=lambda p: p.name, reverse=True)[0])
    return None


def launch_godot_project(
    proj: str,
    on_log: Callable[[str], None],
    on_exit: Callable[[int | None], None],
) -> subprocess.Popen | None:
    p_dir = PROJECTS_ROOT / proj
    exe = find_godot_exe(p_dir)
    if not exe:
        on_log(f"❌ Godot*.exe не найден для {proj}. Положи путь в {proj}/_godot_dir.txt.\n")
        return None
    log_file = p_dir / "run.log"
    proc = subprocess.Popen(
        [exe, "--path", str(p_dir)],
        cwd=str(p_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    def _reader() -> None:
        try:
            with open(log_file, "a", encoding="utf-8") as lf:
                lf.write(f"\n=== GODOT START {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===\n")
                if proc.stdout:
                    for line in proc.stdout:
                        lf.write(line)
                        lf.flush()
                        on_log(line)
        except Exception as exc:
            on_log(f"⚠️ Ошибка чтения потока Godot [{proj}]: {exc}\n")
        finally:
            on_exit(proc.poll())

    threading.Thread(target=_reader, daemon=True).start()
    return proc


def find_archiver() -> tuple[str, str] | None:
    for exe in [shutil.which("7z"), r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files (x86)\7-Zip\7z.exe"]:
        if exe and Path(exe).exists():
            return ("7z", str(exe))
    for exe in [shutil.which("WinRAR"), r"C:\Program Files\WinRAR\WinRAR.exe", r"C:\Program Files (x86)\WinRAR\WinRAR.exe"]:
        if exe and Path(exe).exists():
            return ("rar", str(exe))
    return None


def spawn_logged_process(
    name: str,
    script_path: Path,
    log_name: str,
    on_line: Callable[[str], None],
    on_exit: Callable[[int | None], None],
) -> subprocess.Popen:
    log_file = script_path.parent / log_name
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    proc = subprocess.Popen(
        [sys.executable, "-u", str(script_path)],
        cwd=str(script_path.parent),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        env=env,
    )

    def _reader() -> None:
        try:
            with open(log_file, "a", encoding="utf-8") as lf:
                lf.write(f"\n=== СТАРТ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===\n")
                if proc.stdout:
                    for line in proc.stdout:
                        lf.write(line)
                        lf.flush()
                        on_line(line)
        except Exception as exc:
            on_line(f"⚠️ Ошибка чтения потока [{name}]: {exc}\n")
        finally:
            on_exit(proc.poll())

    threading.Thread(target=_reader, daemon=True).start()
    return proc


def build_twilight_jar(proj: str, on_log: Callable[[str], None], on_done: Callable[[], None]) -> None:
    builder = HELPER_DIR / "jar_builder.py"
    if not builder.exists():
        on_log("❌ Файл jar_builder.py не найден.\n")
        return

    def _run() -> None:
        build_id = f"JAR-{datetime.now().strftime('%H%M%S')}"
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        p_dir = PROJECTS_ROOT / proj
        p_dir.mkdir(parents=True, exist_ok=True)
        jar_log_file = p_dir / "jar_build.log"
        on_log(f"🔨 [{build_id}] Сборка JAR для {proj}...\n")
        si = subprocess.STARTUPINFO() if os.name == "nt" else None
        if si is not None:
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0

        res = subprocess.run(
            [sys.executable, str(builder), proj],
            cwd=str(HELPER_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            startupinfo=si,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
        ok = res.returncode == 0
        status_label = "ГОТОВО" if ok else "ОШИБКА"
        header = f"\n=== [{build_id}] {stamp} | {proj} | {status_label} ===\n"
        try:
            with open(jar_log_file, "a", encoding="utf-8") as jf:
                jf.write(header + out + "\n")
        except Exception:
            pass
        on_log(out + "\n")
        if ok:
            ready_dir = PROJECTS_ROOT.joinpath("ready_" + "plugins")
            ready_dir.mkdir(parents=True, exist_ok=True)
            jars = sorted(
                [j for j in p_dir.rglob("*.jar") if "sources" not in j.name.lower() and "javadoc" not in j.name.lower()],
                key=lambda f: f.stat().st_mtime,
                reverse=True,
            )
            if jars:
                target_jar = ready_dir / jars[0].name
                if jars[0].resolve() != target_jar.resolve():
                    shutil.copy2(jars[0], target_jar)
                on_log(f"📦 [{build_id}] JAR скопирован: {target_jar}\n")
                os.startfile(str(ready_dir))
        record_task_event(
            proj,
            f"[{build_id}] Сборка JAR ({proj})",
            status_label,
            finished_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
            error_log="" if ok else out[-2500:],
        )
        sync_all_history()
        on_done()

    threading.Thread(target=_run, daemon=True).start()


def build_project_archive(proj: str, on_log: Callable[[str], None], on_done: Callable[[], None]) -> None:
    def _run() -> None:
        ARCHIVES_DIR.mkdir(parents=True, exist_ok=True)
        p_dir = PROJECTS_ROOT / proj
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        arch = find_archiver()
        excl = [".git", ".venv", "venv", "__pycache__", "chrome_profile", "*.db"]

        if arch:
            kind, exe = arch
            ext = "7z" if kind == "7z" else "rar"
            out_file = ARCHIVES_DIR / f"{proj}_{stamp}.{ext}"
            on_log(f"🗜 Упаковка {proj} через {kind.upper()} -> {out_file.name}...\n")
            if kind == "7z":
                cmd = [exe, "a", "-t7z", str(out_file), str(p_dir)] + [f"-xr!{x}" for x in excl]
            else:
                cmd = [exe, "a", "-r", "-ep1"] + [f"-x*{x}*" for x in excl] + [str(out_file), str(p_dir)]
            res = subprocess.run(cmd, capture_output=True, text=True)
            ok = res.returncode == 0 and out_file.exists()
        else:
            out_file = ARCHIVES_DIR / f"{proj}_{stamp}.zip"
            on_log(f"🗜 Упаковка {proj} в ZIP -> {out_file.name}...\n")
            out_file.write_bytes(build_project_zip(p_dir))
            ok = out_file.exists()

        if ok:
            on_log(f"✅ Архив готов: {out_file}\n")
            record_task_event(proj, f"Сборка архива ({out_file.name})", "ГОТОВО")
            os.startfile(str(ARCHIVES_DIR))
        else:
            on_log(f"❌ Ошибка архивации {proj}\n")
            record_task_event(proj, f"Сборка архива ({proj})", "ОШИБКА")
        sync_all_history()
        on_done()

    threading.Thread(target=_run, daemon=True).start()
