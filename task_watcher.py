import crash_guard  # noqa: F401
import ast
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

_NO_WIN_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_SI = subprocess.STARTUPINFO() if os.name == "nt" else None
if _SI is not None:
    _SI.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    _SI.wShowWindow = 0

from code_indexer import sync_project_guide
from file_ops import ensure_all_projects_context

BASE_DIR = Path(__file__).parent
CONFIG_FILE = BASE_DIR / "watcher_config.json"
REPORT_FILE = BASE_DIR / "watcher_status.json"

DEFAULT_CONFIG = {
    "projects_root": r"C:\Projects",
    "poll_interval_sec": 5,
    "auto_configure": {
        "create_env_from_example": True,
        "auto_install_requirements": True,
        "init_git_if_missing": True,
    },
    "verify_rules": {
        "syntax_check_py": True,
        "run_smoke_scripts": True,
        "smoke_timeout_sec": 20,
        "ignored_dirs": [
            ".git", ".venv", "venv", "__pycache__",
            ".backups", ".godot", "Library", "Temp"
        ],
        "smoke_entry_candidates": ["check_api.py", "test.py", "verify.py"],
    },
    "watched_projects": [
        "ai_helper", "Hunterjob", "my_bot", "wb_stocks_service", "Exchange"
    ],
}


def load_config() -> dict:
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(
            json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return DEFAULT_CONFIG.copy()
    try:
        data = json.loads(CONFIG_FILE.read_text("utf-8"))
        merged = DEFAULT_CONFIG.copy()
        merged.update(data)
        return merged
    except Exception as e:
        print(f"[WATCHER] Ошибка чтения {CONFIG_FILE.name}: {e}")
        return DEFAULT_CONFIG.copy()


def autoconfigure_project(proj: Path, cfg: dict) -> list[str]:
    actions = []
    ac = cfg.get("auto_configure", {})

    if ac.get("create_env_from_example", True):
        env_file = proj / ".env"
        env_example = proj / ".env.example"
        if not env_file.exists() and env_example.exists():
            shutil.copy2(env_example, env_file)
            actions.append("создан .env из .env.example")

    if ac.get("init_git_if_missing", True):
        if not (proj / ".git").exists():
            subprocess.run(["git", "init"], cwd=proj, capture_output=True, creationflags=_NO_WIN_FLAGS, startupinfo=_SI)
            actions.append("инициализирован git")

    if ac.get("auto_install_requirements", True):
        req_file = proj / "requirements.txt"
        marker = proj / ".watcher_req_mtime"
        if req_file.exists():
            mtime = str(req_file.stat().st_mtime)
            prev_mtime = marker.read_text("utf-8").strip() if marker.exists() else ""
            if mtime != prev_mtime:
                res = subprocess.run(
                    [sys.executable, "-m", "pip", "install", "-r", str(req_file), "--quiet"],
                    cwd=proj,
                    capture_output=True,
                    text=True,
                    timeout=120,
                    creationflags=_NO_WIN_FLAGS,
                    startupinfo=_SI,
                )
                if res.returncode == 0:
                    marker.write_text(mtime, encoding="utf-8")
                    actions.append("установлены зависимости из requirements.txt")
                else:
                    actions.append(f"ошибка pip: {res.stderr.strip()[:120]}")

    return actions


_PYTEST_STATE: dict[str, float] = {"last_mtime": 0.0}

def _latest_py_mtime(proj: Path, ignored: set[str]) -> float:
    latest = 0.0
    for f in proj.rglob("*.py"):
        if any(part in ignored for part in f.parts):
            continue
        try:
            mt = f.stat().st_mtime
            if mt > latest:
                latest = mt
        except Exception:
            pass
    return latest

def _run_integrity_pytest(proj: Path) -> dict | None:
    test_file = proj / "tests" / "test_integrity.py"
    if not test_file.exists():
        return None
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(test_file), "-q", "--tb=short"],
            cwd=proj,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=30,
            creationflags=_NO_WIN_FLAGS,
            startupinfo=_SI,
        )
        out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return {
            "script": "pytest tests/test_integrity.py",
            "ok": proc.returncode == 0,
            "code": proc.returncode,
            "tail": out[-600:],
        }
    except subprocess.TimeoutExpired:
        return {
            "script": "pytest tests/test_integrity.py",
            "ok": False,
            "code": -1,
            "tail": "таймаут pytest 30с",
        }
    except Exception as exc:
        return {
            "script": "pytest tests/test_integrity.py",
            "ok": False,
            "code": -1,
            "tail": f"ошибка запуска pytest: {exc}",
        }

def verify_project_files(proj: Path, cfg: dict) -> dict:
    rules = cfg.get("verify_rules", {})
    ignored = set(rules.get("ignored_dirs", []))
    py_errors = []
    checked_count = 0
    local_modules = {p.stem for p in proj.glob("*.py")}

    if rules.get("syntax_check_py", True):
        for f in sorted(proj.rglob("*.py")):
            if any(part in ignored for part in f.parts):
                continue
            checked_count += 1
            try:
                src = f.read_text("utf-8")
                tree = ast.parse(src, filename=str(f))
                for node in tree.body:
                    if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                        mod_root = node.module.split(".")[0]
                        if mod_root in local_modules and not (proj / f"{mod_root}.py").exists():
                            py_errors.append(f"{f.relative_to(proj).as_posix()}:{node.lineno}: ImportError: модуль '{mod_root}' не найден")
            except SyntaxError as se:
                line_snip = (se.text or "").strip()
                detail = f" | код: {line_snip}" if line_snip else ""
                py_errors.append(f"{f.relative_to(proj).as_posix()}:{se.lineno}: SyntaxError: {se.msg}{detail}")
            except Exception as exc:
                py_errors.append(f"{f.relative_to(proj).as_posix()}: {type(exc).__name__}: {exc}")

    if not py_errors and checked_count > 0:
        try:
            sync_project_guide(proj)
        except Exception:
            pass

    smoke_results = []
    if rules.get("run_smoke_scripts", True) and not py_errors:
        timeout = rules.get("smoke_timeout_sec", 20)
        for cand in rules.get("smoke_entry_candidates", []):
            script = proj / cand
            if script.exists():
                try:
                    proc = subprocess.run(
                        [sys.executable, str(script)],
                        cwd=proj,
                        capture_output=True,
                        text=True,
                        errors="replace",
                        timeout=timeout,
                        creationflags=_NO_WIN_FLAGS,
                        startupinfo=_SI,
                    )
                    smoke_results.append({
                        "script": cand,
                        "ok": proc.returncode == 0,
                        "code": proc.returncode,
                        "tail": (proc.stderr or proc.stdout or "").strip()[-200:],
                    })
                except subprocess.TimeoutExpired:
                    smoke_results.append({
                        "script": cand,
                        "ok": False,
                        "code": -1,
                        "tail": f"таймаут {timeout}с",
                    })

        if proj.resolve() == BASE_DIR.resolve():
            cur_mt = _latest_py_mtime(proj, ignored)
            if cur_mt > _PYTEST_STATE["last_mtime"]:
                _PYTEST_STATE["last_mtime"] = cur_mt
                pt_res = _run_integrity_pytest(proj)
                if pt_res is not None:
                    smoke_results.append(pt_res)
                    if not pt_res["ok"]:
                        _enqueue_autofix_tasks(proj.name, {"syntax_errors": [f"pytest tests/test_integrity.py: {pt_res['tail'][:240]}"]})

    return {
        "checked_py": checked_count,
        "syntax_ok": len(py_errors) == 0,
        "syntax_errors": py_errors,
        "smoke": smoke_results,
    }


def parse_tasks_summary(proj: Path) -> dict:
    tf = proj / "tasks.txt"
    if not tf.exists():
        return {"pending": 0, "done": 0, "failed": 0, "skipped": 0, "next_task": None}

    pending, done, failed, skipped = [], [], [], []
    for raw in tf.read_text("utf-8").splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("[DONE]"):
            done.append(s)
        elif s.startswith("[FAILED]"):
            failed.append(s)
        elif s.startswith("[SKIPPED]"):
            skipped.append(s)
        else:
            pending.append(s)

    return {
        "pending": len(pending),
        "done": len(done),
        "failed": len(failed),
        "skipped": len(skipped),
        "next_task": pending[0] if pending else None,
    }


def scan_once() -> dict:
    cfg = load_config()
    root = Path(cfg.get("projects_root", r"C:\Projects"))
    ensure_all_projects_context(root)
    watched = cfg.get("watched_projects", [])
    report = {
        "pid": os.getpid(),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "projects": {},
    }

    for name in watched:
        proj = root / name
        if not proj.exists() or not proj.is_dir():
            report["projects"][name] = {"exists": False}
            continue

        ac_actions = autoconfigure_project(proj, cfg)
        tasks_info = parse_tasks_summary(proj)
        verify_info = verify_project_files(proj, cfg)

        if not verify_info.get("syntax_ok", True):
            _enqueue_autofix_tasks(name, verify_info)

        report["projects"][name] = {
            "exists": True,
            "autoconfigure": ac_actions,
            "tasks": tasks_info,
            "verify": verify_info,
        }

    prev_digests = _load_saved_digests()
    if prev_digests:
        report["last_digests"] = prev_digests
    REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _enqueue_autofix_tasks(proj_name: str, verify_info: dict) -> None:
    errs = verify_info.get("syntax_errors") or []
    if not errs:
        return
    try:
        from engine import STATE, log
        from task_queue import append_unique_tasks
        tasks_to_add = [
            f"Проект: {proj_name} | Исправь синтаксическую ошибку в файле ({err})"
            for err in errs[:3]
        ]
        added = append_unique_tasks(BASE_DIR, tasks_to_add)
        if added > 0:
            STATE["paused"] = False
            log(f"🛠️ Watcher поставил {added} задач(и) автопочинки для {proj_name}")
    except Exception:
        pass


def diagnose_stall_reason() -> str:
    import urllib.request

    if (BASE_DIR / "STOP.flag").exists():
        return "Активен файл STOP.flag (ручной стоп)."
    for log_name in ("crash_log.txt", "boot_crash.log", "autopilot.log", "run.log"):
        lf = BASE_DIR / log_name
        if lf.exists():
            tail = lf.read_text("utf-8", errors="ignore").splitlines()[-25:]
            for line in reversed(tail):
                if any(k in line for k in ("SyntaxError", "Traceback", "ValueError", "ImportError", "NameError", "IndentationError")):
                    return f"Сбой в {log_name}: {line.strip()[:160]}"
    try:
        raw = urllib.request.urlopen("http://127.0.0", timeout=2).read().decode("utf-8")
        st = json.loads(raw)
        if st.get("manual_stop"):
            return "Включён ручной стоп (manual_stop)."
        workers = st.get("workers") or []
        if not workers:
            return "Нет активных вкладок браузера в workers (открой Gemini/ChatGPT/Qwen и нажми F5)."
        cd = [w for w in workers if str(w.get("status", "")).lower() == "cooldown"]
        if cd:
            return f"Воркер на cooldown ({cd[0].get('provider', 'LLM')}) — ждём снятия лимита."
        if st.get("current_task"):
            return f"Воркер браузера ({workers[0].get('worker_id', 'tab')}) получил задачу, но не отвечает (нажми F5 во вкладке чата)."
        return "Очередь не подхвачена автопилотом (проверь автопробуждение или нажми 🔄 Сброс шага)."
    except Exception as exc:
        return f"Сервер автопилота (порт 8765) не отвечает: {exc}"


def _wake_autopilot_bg() -> None:
    import threading
    import urllib.request

    def _run() -> None:
        try:
            req = urllib.request.Request(
                "http://127.0.0",
                data=b'{"action":"watcher_ping","status":"online"}',
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=2)
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def _rotate_run_log(max_lines: int = 2000, keep_lines: int = 1000) -> None:
    log_path = BASE_DIR / "run.log"
    if not log_path.exists():
        return
    try:
        lines = log_path.read_text("utf-8", errors="replace").splitlines()
        if len(lines) > max_lines:
            trimmed = lines[-keep_lines:]
            header = f"[{datetime.now().strftime('%H:%M:%S')}] 🧹 Авторотация run.log: оставлено {len(trimmed)} из {len(lines)} строк"
            log_path.write_text("\n".join([header] + trimmed) + "\n", encoding="utf-8")
    except Exception:
        pass


def _project_digest(pdata: dict) -> str:
    t = pdata.get("tasks", {})
    v = pdata.get("verify", {})
    ac = pdata.get("autoconfigure", [])
    smoke_errs = [s for s in (v.get("smoke") or []) if not s.get("ok")]
    return json.dumps(
        {
            "p": t.get("pending", 0),
            "d": t.get("done", 0),
            "f": t.get("failed", 0),
            "py": v.get("checked_py", 0),
            "err": v.get("syntax_errors", []),
            "smoke": smoke_errs,
            "ac": ac,
        },
        ensure_ascii=False,
        sort_keys=True,
    )


def _load_saved_digests() -> dict[str, str]:
    if not REPORT_FILE.exists():
        return {}
    try:
        data = json.loads(REPORT_FILE.read_text("utf-8"))
        saved = data.get("last_digests")
        return dict(saved) if isinstance(saved, dict) else {}
    except Exception:
        return {}

def _save_digests(digests: dict[str, str]) -> None:
    try:
        data: dict = {}
        if REPORT_FILE.exists():
            data = json.loads(REPORT_FILE.read_text("utf-8"))
        data["last_digests"] = digests
        REPORT_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

def watch_loop() -> None:
    _rotate_run_log()
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔍 Task Watcher запущен по конфигу {CONFIG_FILE.name}", flush=True)
    last_digests: dict[str, str] = _load_saved_digests()
    cycle_count = 0
    while True:
        cfg = load_config()
        interval = max(2, int(cfg.get("poll_interval_sec", 5)))
        cycle_count += 1
        if cycle_count % 30 == 0:
            _rotate_run_log()
        try:
            rep = scan_once()
            total_pending = sum(
                p.get("tasks", {}).get("pending", 0)
                for p in rep["projects"].values()
                if p.get("exists")
            )
            if total_pending > 0 and not (BASE_DIR / "STOP.flag").exists():
                _wake_autopilot_bg()

            ts = datetime.now().strftime("%H:%M:%S")
            digests_changed = False
            for pname, pdata in rep["projects"].items():
                if not pdata.get("exists"):
                    continue
                digest = _project_digest(pdata)
                if last_digests.get(pname) == digest:
                    continue
                last_digests[pname] = digest
                digests_changed = True

                t = pdata["tasks"]
                v = pdata["verify"]
                ac = pdata["autoconfigure"]
                smoke_fails = [s for s in (v.get("smoke") or []) if not s.get("ok")]

                is_empty_idle = (
                    t["pending"] == 0
                    and t["done"] == 0
                    and t["failed"] == 0
                    and v["syntax_ok"]
                    and not smoke_fails
                    and not ac
                )
                if is_empty_idle:
                    continue

                status_icon = "✅" if (v["syntax_ok"] and t["failed"] == 0 and not smoke_fails) else "⚠️"
                extra = f" | автонастройка: {', '.join(ac)}" if ac else ""
                print(
                    f"[{ts}] {status_icon} [{pname}] В очереди: {t['pending']}, "
                    f"Готово: {t['done']}, Провалено: {t['failed']} | "
                    f"Проверено .py: {v['checked_py']}{extra}",
                    flush=True,
                )
                for err in v.get("syntax_errors") or []:
                    print(f"[{ts}] ❌ [{pname}] AST/Синтаксис -> {err}", flush=True)
                for sf in smoke_fails:
                    print(
                        f"[{ts}] ❌ [{pname}] Smoke-тест {sf.get('script')} (код {sf.get('code')}): {sf.get('tail')}",
                        flush=True,
                    )
        except Exception as e:
            import traceback
            print(f"[WATCHER] Ошибка цикла проверки: {e}\n{traceback.format_exc()}", flush=True)
        time.sleep(interval)


if __name__ == "__main__":
    if "--once" in sys.argv:
        res = scan_once()
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        watch_loop()
