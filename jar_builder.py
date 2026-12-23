import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, scrolledtext

RUN_LOG_PATH = Path(__file__).parent / "run.log"
_COMPILER_ERR_RE = re.compile(
    r"(?:^|\s)([^\s:]+\.java):(\d+)(?::\d+)?:\s*(?:error|ошибка|\[ERROR\])?:?\s*(.+)",
    re.IGNORECASE,
)


def _append_run_log(lines: list[str]) -> None:
    try:
        ts = datetime.now().strftime("%H:%M:%S")
        formatted = "\n".join(f"[{ts}] {ln}" for ln in lines if ln.strip()) + "\n"
        with RUN_LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(formatted)
    except Exception:
        pass


def _count_compiled_classes(proj: Path) -> int:
    total = 0
    for rel_dir in ("build/classes", "target/classes"):
        d = proj / rel_dir
        if d.exists():
            total += sum(1 for _ in d.rglob("*.class"))
    return total


def _extract_compiler_errors(output_lines: list[str]) -> list[str]:
    parsed: list[str] = []
    for raw in output_lines:
        clean = raw.strip()
        m = _COMPILER_ERR_RE.search(clean)
        if m:
            parsed.append(f"{m.group(1)}:{m.group(2)} -> {m.group(3).strip()}")
        elif "[ERROR]" in clean or "error:" in clean.lower() or "FAILURE:" in clean:
            parsed.append(clean)
    return list(dict.fromkeys(parsed))

CONFIG_PATH = Path(__file__).parent / "jar_builder_cfg.json"
PROJECTS_ROOT = Path(r"C:\Projects")
DEFAULT_PROJECT = r"C:\Projects\TwilightBreweryAddon"
READY_DIR = Path(r"C:\Projects\ready_plugins")


def find_java_home() -> str | None:
    env_java = os.environ.get("JAVA_HOME", "").strip()
    if env_java and (Path(env_java) / "bin" / "java.exe").exists():
        return env_java

    java_which = shutil.which("java")
    if java_which:
        parent = Path(java_which).resolve().parent.parent
        if (parent / "bin" / "java.exe").exists():
            return str(parent)

    search_roots = [
        Path(r"C:\Program Files\Java"),
        Path(r"C:\Program Files\Eclipse Adoptium"),
        Path(r"C:\Program Files\Microsoft"),
        Path(r"C:\Program Files\BellSoft"),
        Path(r"C:\Program Files\Amazon Corretto"),
        Path.home() / ".jdks",
        Path.home() / "AppData" / "Local" / "Programs",
    ]
    candidates: list[Path] = []
    for root in search_roots:
        if root.exists():
            for exe in root.rglob("bin/java.exe"):
                candidates.append(exe.parent.parent)

    if not candidates:
        return None

    jdk21 = [c for c in candidates if "21" in c.name]
    best = sorted(jdk21 or candidates, key=lambda p: p.name, reverse=True)[0]
    return str(best)


def find_gradle_exe() -> str:
    if shutil.which("gradle"):
        return "gradle"
    search_roots = [
        Path.home() / ".gradle" / "wrapper" / "dists",
        Path(r"C:\Gradle"),
        Path(r"C:\Program Files\Gradle"),
        Path.home() / "scoop" / "apps" / "gradle",
    ]
    for root in search_roots:
        if root.exists():
            found = sorted(root.rglob("gradle.bat"), reverse=True)
            if found:
                return str(found[0])
    return "gradle"


def detect_build_command(proj: Path) -> tuple[list[str], Path] | None:
    if (proj / "gradlew.bat").exists():
        return ["cmd.exe", "/c", "gradlew.bat", "build", "--no-daemon"], proj / "build" / "libs"
    if (proj / "build.gradle").exists() or (proj / "build.gradle.kts").exists():
        gradle_bin = find_gradle_exe()
        return ["cmd.exe", "/c", gradle_bin, "build", "--no-daemon"], proj / "build" / "libs"
    if (proj / "pom.xml").exists():
        return ["cmd.exe", "/c", "mvn", "clean", "package"], proj / "target"
    return None


def build_jar_project(proj: Path, log_fn=print, open_dir: bool = False) -> bool:
    if not proj.exists() or not proj.is_dir():
        msg = f"❌ [{proj.name}] Папка не найдена: {proj}"
        log_fn(msg)
        _append_run_log([msg])
        return False

    detected = detect_build_command(proj)
    if not detected:
        msg = f"❌ [{proj.name}] В папке не найден build.gradle(.kts) или pom.xml!"
        log_fn(msg)
        _append_run_log([msg])
        return False

    env = os.environ.copy()
    java_home = find_java_home()
    if java_home:
        env["JAVA_HOME"] = java_home
        env["PATH"] = f"{java_home}\\bin;{env.get('PATH', '')}"
        log_fn(f"☕ JAVA_HOME: {java_home}")
    else:
        log_fn("⚠️ JDK не найден автоматически, пробую системный PATH...")

    cmd, out_dir = detected
    cmd_str = " ".join(cmd[2:])
    log_fn(f"🚀 Запуск сборки [{proj.name}] в {proj}...")
    log_fn(f"▶ Команда: {cmd_str}\n")
    _append_run_log([f"🔨 [{proj.name}] Старт компиляции JAR | Команда: {cmd_str} | CWD: {proj}"])

    si = subprocess.STARTUPINFO() if os.name == "nt" else None
    if si is not None:
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0

    t0 = time.perf_counter()
    proc = subprocess.Popen(
        cmd,
        cwd=str(proj),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        startupinfo=si,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )

    assert proc.stdout is not None
    output_lines: list[str] = []
    for line in proc.stdout:
        clean_line = line.rstrip()
        output_lines.append(clean_line)
        log_fn(clean_line)

    code = proc.wait()
    elapsed = time.perf_counter() - t0
    class_count = _count_compiled_classes(proj)

    if code != 0:
        err_details = _extract_compiler_errors(output_lines)
        log_fn(f"\n💥 ОШИБКА СБОРКИ [{proj.name}] (код: {code}, время: {elapsed:.2f}с). Проверь лог выше!")
        run_entries = [
            f"💥 [{proj.name}] ОШИБКА КОМПИЛЯЦИИ JAR (код выхода: {code}, время: {elapsed:.2f}с, .class: {class_count})",
            f"   Команда: {cmd_str}",
        ]
        if err_details:
            run_entries.append("   Обнаруженные ошибки компилятора:")
            for ed in err_details[:30]:
                run_entries.append(f"     • {ed}")
        tail_dump = "\n".join(output_lines[-60:])
        run_entries.append(f"   --- Полный вывод компилятора (stdout/stderr) ---\n{tail_dump}\n   --- Конец вывода ---")
        _append_run_log(run_entries)
        return False

    jars = [
        f for f in out_dir.glob("*.jar")
        if not f.name.endswith(("-plain.jar", "-sources.jar", "-javadoc.jar"))
    ] if out_dir.exists() else []

    if not jars:
        msg = f"⚠️ [{proj.name}] Сборка завершилась за {elapsed:.2f}с (.class: {class_count}), но .jar не найден в {out_dir}"
        log_fn(f"\n{msg}")
        _append_run_log([msg])
        return False

    newest_jar = max(jars, key=lambda f: f.stat().st_mtime)
    READY_DIR.mkdir(parents=True, exist_ok=True)
    dest = READY_DIR / newest_jar.name
    shutil.copy2(newest_jar, dest)
    size_kb = dest.stat().st_size / 1024.0

    log_fn(f"\n✅ ГОТОВО! Собран плагин: {newest_jar.name} ({size_kb:.1f} КБ, .class: {class_count}, время: {elapsed:.2f}с)")
    log_fn(f"📦 Скопировано в: {dest}")
    _append_run_log([
        f"✅ [{proj.name}] JAR успешно собран за {elapsed:.2f}с | .class файлов: {class_count} | Размер: {size_kb:.1f} КБ | Путь: {dest}"
    ])
    if open_dir:
        os.startfile(str(READY_DIR))
    return True


class JarBuilderApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("🔨 Minecraft Plugin JAR Builder")
        self.geometry("680x440")
        self.configure(bg="#0f1115")
        self.resizable(True, True)

        self._build_ui()
        self._load_config()

    def _build_ui(self):
        top = tk.Frame(self, bg="#0f1115")
        top.pack(fill="x", padx=14, pady=(14, 8))

        tk.Label(
            top,
            text="Путь к папке проекта (с build.gradle.kts или pom.xml):",
            bg="#0f1115",
            fg="#c9d1d9",
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        path_row = tk.Frame(top, bg="#0f1115")
        path_row.pack(fill="x")

        self.entry_path = tk.Entry(
            path_row,
            bg="#161b22",
            fg="#ffffff",
            insertbackground="#ffffff",
            relief="flat",
            font=("Consolas", 11),
        )
        self.entry_path.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))

        tk.Button(
            path_row,
            text="📂 Обзор...",
            command=self._browse_folder,
            bg="#21262d",
            fg="#e6edf3",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            padx=12,
        ).pack(side="right", ipady=4)

        btn_row = tk.Frame(self, bg="#0f1115")
        btn_row.pack(fill="x", padx=14, pady=6)

        self.btn_build = tk.Button(
            btn_row,
            text="🔨 СОБРАТЬ .JAR",
            command=self._start_build,
            bg="#238636",
            fg="#ffffff",
            relief="flat",
            font=("Segoe UI", 11, "bold"),
            cursor="hand2",
            pady=8,
        )
        self.btn_build.pack(side="left", fill="x", expand=True, padx=(0, 8))

        tk.Button(
            btn_row,
            text="📁 Открыть папку с JAR",
            command=self._open_output_dir,
            bg="#1f6feb",
            fg="#ffffff",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            padx=14,
            pady=8,
        ).pack(side="right")

        self.log_box = scrolledtext.ScrolledText(
            self,
            bg="#090b0e",
            fg="#7ee787",
            font=("Consolas", 10),
            relief="flat",
            wrap="word",
        )
        self.log_box.pack(fill="both", expand=True, padx=14, pady=(6, 14))

    def _load_config(self):
        path = DEFAULT_PROJECT
        if CONFIG_PATH.exists():
            try:
                data = json.loads(CONFIG_PATH.read_text("utf-8"))
                path = data.get("last_path", DEFAULT_PROJECT)
            except Exception:
                pass
        self.entry_path.delete(0, "end")
        self.entry_path.insert(0, path)

    def _save_config(self, path: str):
        try:
            CONFIG_PATH.write_text(json.dumps({"last_path": path}, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _browse_folder(self):
        chosen = filedialog.askdirectory(initialdir=self.entry_path.get() or r"C:\Projects")
        if chosen:
            norm = str(Path(chosen))
            self.entry_path.delete(0, "end")
            self.entry_path.insert(0, norm)
            self._save_config(norm)

    def _log(self, text: str):
        self.after(0, self._append_log, text)

    def _append_log(self, text: str):
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")

    def _open_output_dir(self):
        target = READY_DIR if READY_DIR.exists() else Path(self.entry_path.get())
        if target.exists():
            os.startfile(str(target))

    def _start_build(self):
        raw = self.entry_path.get().strip().strip('"')
        proj = Path(raw)
        if not proj.exists() or not proj.is_dir():
            self._log(f"❌ Папка не найдена: {proj}")
            return

        self._save_config(str(proj))
        self.log_box.delete("1.0", "end")
        self.btn_build.configure(state="disabled", text="⏳ Идёт сборка...")
        threading.Thread(target=self._build_worker, args=(proj,), daemon=True).start()

    def _build_worker(self, proj: Path):
        try:
            build_jar_project(proj, log_fn=self._log, open_dir=True)
        except Exception as e:
            self._log(f"\n💥 Сбой сборщика: {e}")
        finally:
            self.after(0, lambda: self.btn_build.configure(state="normal", text="🔨 СОБРАТЬ .JAR"))


def _resolve_cli_project(arg: str) -> Path:
    raw = arg.strip().strip('"')
    p = Path(raw)
    if p.exists() and p.is_dir():
        return p
    return PROJECTS_ROOT / raw


if __name__ == "__main__":
    if len(sys.argv) > 1:
        target_proj = _resolve_cli_project(sys.argv[1])
        ok = build_jar_project(target_proj, log_fn=lambda m: print(m, flush=True), open_dir=False)
        sys.exit(0 if ok else 1)
    JarBuilderApp().mainloop()
