import os
import shutil
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable

from git_export import build_project_zip
from tracker_excel import PROJECTS_ROOT, record_task_event, sync_all_history

HELPER_DIR = Path(__file__).resolve().parent
ARCHIVES_DIR = PROJECTS_ROOT / "ready_archives"


def find_archiver() -> tuple[str, str] | None:
    for exe in [shutil.which("7z"), r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files (x86)\7-Zip\7z.exe"]:
        if exe and Path(exe).exists():
            return ("7z", str(exe))
    for exe in [shutil.which("WinRAR"), r"C:\Program Files\WinRAR\WinRAR.exe", r"C:\Program Files (x86)\WinRAR\WinRAR.exe"]:
        if exe and Path(exe).exists():
            return ("rar", str(exe))
    return None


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

        run_log = HELPER_DIR / "run.log"
        t0 = datetime.now()
        cmd = [sys.executable, str(builder), proj]
        res = subprocess.run(
            cmd,
            cwd=str(HELPER_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            startupinfo=si,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        elapsed = (datetime.now() - t0).total_seconds()
        out = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
        ok = res.returncode == 0
        status_label = "ГОТОВО" if ok else "ОШИБКА"
        header = f"\n=== [{build_id}] {stamp} | {proj} | {status_label} ({elapsed:.2f}с) ===\n"
        try:
            with open(jar_log_file, "a", encoding="utf-8") as jf:
                jf.write(header + out + "\n")
        except Exception:
            pass
        on_log(out + "\n")
        ts_now = datetime.now().strftime("%H:%M:%S")
        class_cnt = sum(
            1
            for sub in ("build/classes", "target/classes")
            if (p_dir / sub).exists()
            for _ in (p_dir / sub).rglob("*.class")
        )
        if ok:
            ready_dir = PROJECTS_ROOT.joinpath("ready_plugins")
            ready_dir.mkdir(parents=True, exist_ok=True)
            jars = sorted(
                [j for j in p_dir.rglob("*.jar") if "sources" not in j.name.lower() and "javadoc" not in j.name.lower()],
                key=lambda f: f.stat().st_mtime,
                reverse=True,
            )
            jar_dest_str = "не найден"
            if jars:
                target_jar = ready_dir / jars[0].name
                if jars[0].resolve() != target_jar.resolve():
                    shutil.copy2(jars[0], target_jar)
                jar_dest_str = str(target_jar)
                on_log(f"📦 [{build_id}] JAR скопирован: {target_jar}\n")
                os.startfile(str(ready_dir))
            try:
                with open(run_log, "a", encoding="utf-8") as rl:
                    rl.write(
                        f"[{ts_now}] ✅ [{build_id}] [{proj}] Сборка завершена за {elapsed:.2f}с | "
                        f".class: {class_cnt} | JAR: {jar_dest_str}\n"
                    )
            except Exception:
                pass
        else:
            try:
                with open(run_log, "a", encoding="utf-8") as rl:
                    rl.write(
                        f"[{ts_now}] 💥 [{build_id}] [{proj}] Сборка провалена (код: {res.returncode}, время: {elapsed:.2f}с, .class: {class_cnt})\n"
                        f"[{ts_now}]    Команда: {' '.join(cmd)}\n"
                        f"[{ts_now}]    Лог ошибок:\n{out[-3000:]}\n"
                    )
            except Exception:
                pass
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
