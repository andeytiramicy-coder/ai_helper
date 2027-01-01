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
            ".backups", ".godot", "Library", "Temp",
            "_archive", "_archive_trash"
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
_CORE_AI_HELPER_MODULES = {
    "engine.py",
    "file_ops.py",
    "task_queue.py",
    "task_watcher.py",
    "code_indexer.py",
    "validator.py",
    "recovery_guard.py",
    "detailed_logger.py",
    "factory_kernel.py",
    "autopilot.py",
    "hub_core.py",
    "hub_runners.py",
    "hub_services.py",
    "hub_actions.py",
    "desktop_hub.py",
    "tests/test_integrity.py",
}


def _append_run_log(lines: list[str]) -> None:
    try:
        log_path = BASE_DIR / "run.log"
        ts = datetime.now().strftime("%H:%M:%S")
        formatted = "\n".join(f"[{ts}] {ln}" for ln in lines if ln.strip()) + "\n"
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(formatted)
    except Exception:
        pass


def _latest_core_py_mtime(proj: Path, ignored: set[str]) -> float:
    latest = 0.0
    for rel in _CORE_AI_HELPER_MODULES:
        f = proj / rel
        if f.exists():
            try:
                mt = f.stat().st_mtime
                if mt > latest:
                    latest = mt
            except Exception:
                pass
    if latest == 0.0:
        for f in proj.glob("*.py"):
            if any(part in ignored for part in f.parts):
                continue
            try:
                mt = f.stat().st_mtime
                if mt > latest:
                    latest = mt
            except Exception:
                pass
    return latest


def _check_project_imports(proj: Path, ignored: set[str], local_modules: set[str]) -> list[str]:
    import importlib.util

    errs: list[str] = []
    stdlib_names = set(getattr(sys, "stdlib_module_names", set())) | set(sys.builtin_module_names)
    checked_cache: dict[str, bool] = {}

    def _module_exists(mod_name: str) -> bool:
        if mod_name in checked_cache:
            return checked_cache[mod_name]
        if mod_name in local_modules or mod_name in stdlib_names:
            checked_cache[mod_name] = True
            return True
        if (proj / f"{mod_name}.py").exists() or (proj / mod_name / "__init__.py").exists():
            checked_cache[mod_name] = True
            return True
        try:
            found = importlib.util.find_spec(mod_name) is not None
        except Exception:
            found = False
        checked_cache[mod_name] = found
        return found

    for f in sorted(proj.rglob("*.py")):
        if any(part in ignored for part in f.parts):
            continue
        try:
            tree = ast.parse(f.read_text("utf-8"), filename=str(f))
        except Exception:
            continue
        rel_f = f.relative_to(proj).as_posix()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    if not _module_exists(root_mod):
                        errs.append(f"{rel_f}:{node.lineno}: ImportError: модуль '{alias.name}' не найден")
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                root_mod = node.module.split(".")[0]
                if not _module_exists(root_mod):
                    errs.append(f"{rel_f}:{node.lineno}: ImportError: модуль '{node.module}' не найден")
                elif root_mod in local_modules and (proj / f"{root_mod}.py").exists():
                    target_py = proj / f"{root_mod}.py"
                    try:
                        t_tree = ast.parse(target_py.read_text("utf-8"))
                        exported = set()

                        def _collect_exports(stmts: list[ast.stmt]) -> None:
                            for tnode in stmts:
                                if isinstance(tnode, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                                    exported.add(tnode.name)
                                elif isinstance(tnode, ast.Assign):
                                    for tgt in tnode.targets:
                                        if isinstance(tgt, ast.Name):
                                            exported.add(tgt.id)
                                            if tgt.id == "__all__" and isinstance(tnode.value, (ast.List, ast.Tuple, ast.Set)):
                                                for elt in tnode.value.elts:
                                                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                                        exported.add(elt.value)
                                elif isinstance(tnode, ast.AugAssign) and isinstance(tnode.target, ast.Name) and tnode.target.id == "__all__":
                                    if isinstance(tnode.value, (ast.List, ast.Tuple, ast.Set)):
                                        for elt in tnode.value.elts:
                                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                                exported.add(elt.value)
                                elif isinstance(tnode, ast.AnnAssign) and isinstance(tnode.target, ast.Name):
                                    exported.add(tnode.target.id)
                                    if tnode.target.id == "__all__" and isinstance(tnode.value, (ast.List, ast.Tuple, ast.Set)):
                                        for elt in tnode.value.elts:
                                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                                exported.add(elt.value)
                                elif isinstance(tnode, (ast.Import, ast.ImportFrom)):
                                    for al in tnode.names:
                                        exported.add(al.asname or al.name.split(".")[0])
                                elif isinstance(tnode, ast.If):
                                    _collect_exports(tnode.body)
                                    _collect_exports(tnode.orelse)
                                elif isinstance(tnode, ast.Try):
                                    _collect_exports(tnode.body)
                                    for handler in tnode.handlers:
                                        _collect_exports(handler.body)
                                    _collect_exports(tnode.orelse)
                                    _collect_exports(tnode.finalbody)

                        _collect_exports(t_tree.body)
                        for alias in node.names:
                            if alias.name != "*" and alias.name not in exported:
                                errs.append(
                                    f"{rel_f}:{node.lineno}: ImportError: cannot import name '{alias.name}' from '{node.module}'"
                                )
                    except Exception:
                        pass
    return errs


def _run_integrity_pytest(proj: Path) -> tuple[bool, list[str]]:
    test_file = proj / "tests" / "test_integrity.py"
    if proj.name != "ai_helper" or not test_file.exists():
        return True, []
    rules_ignored = set(DEFAULT_CONFIG["verify_rules"]["ignored_dirs"])
    latest = _latest_core_py_mtime(proj, rules_ignored)
    if latest <= _PYTEST_STATE["last_mtime"]:
        return True, []
    _PYTEST_STATE["last_mtime"] = latest
    try:
        res = subprocess.run(
            [sys.executable, "-m", "pytest", str(test_file), "-q", "--tb=short"],
            cwd=proj,
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=_NO_WIN_FLAGS,
            startupinfo=_SI,
        )
        if res.returncode == 0:
            return True, []
        out = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
        if "No module named pytest" in out:
            _append_run_log(["⚠️ pytest не установлен в текущем Python — пропуск автотеста целостности"])
            return True, []
        tail_lines = [ln.strip() for ln in out.splitlines() if ln.strip()][-12:]
        _append_run_log([f"❌ pytest tests/test_integrity.py провален (код {res.returncode}):"] + tail_lines)
        summary = " | ".join(tail_lines[-4:])[:240]
        return False, [f"tests/test_integrity.py: pytest failed -> {summary}"]
    except Exception as exc:
        _append_run_log([f"⚠️ Ошибка запуска pytest: {exc}"])
        return True, []


__all__ = ["load_config", "autoconfigure_project", "verify_project_files", "parse_tasks_summary", "scan_once", "diagnose_stall_reason", "watch_loop"]


def verify_project_files(proj: Path, cfg: dict) -> dict:
    rules = cfg.get("verify_rules", {})
    ignored = set(rules.get("ignored_dirs", []))
    checked_py = 0
    syntax_errors: list[str] = []
    local_modules: set[str] = set()

    for f in proj.rglob("*.py"):
        if any(part in ignored for part in f.parts):
            continue
        local_modules.add(f.stem)

    if rules.get("syntax_check_py", True):
        for f in sorted(proj.rglob("*.py")):
            if any(part in ignored for part in f.parts):
                continue
            checked_py += 1
            rel_f = f.relative_to(proj).as_posix()
            try:
                src = f.read_text("utf-8")
                ast.parse(src, filename=str(f))
            except SyntaxError as exc:
                syntax_errors.append(f"{rel_f}:{exc.lineno}: SyntaxError: {exc.msg}")
            except Exception as exc:
                syntax_errors.append(f"{rel_f}: Error: {exc}")

        syntax_errors.extend(_check_project_imports(proj, ignored, local_modules))
        _, pytest_errs = _run_integrity_pytest(proj)
        syntax_errors.extend(pytest_errs)

    smoke_results: list[dict] = []
    if rules.get("run_smoke_scripts", True):
        timeout_sec = int(rules.get("smoke_timeout_sec", 20))
        for script_name in rules.get("smoke_entry_candidates", []):
            sp = proj / script_name
            if not sp.exists():
                continue
            try:
                res = subprocess.run(
                    [sys.executable, str(sp)],
                    cwd=proj,
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec,
                    creationflags=_NO_WIN_FLAGS,
                    startupinfo=_SI,
                )
                out = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
                smoke_results.append({
                    "script": script_name,
                    "ok": res.returncode == 0,
                    "code": res.returncode,
                    "tail": out.splitlines()[-1][:160] if out else "",
                })
            except Exception as exc:
                smoke_results.append({
                    "script": script_name,
                    "ok": False,
                    "code": -1,
                    "tail": str(exc)[:160],
                })

    return {
        "checked_py": checked_py,
        "syntax_ok": len(syntax_errors) == 0,
        "syntax_errors": syntax_errors,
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
        tasks_to_add: list[str] = []
        for raw_err in errs[:5]:
            err = str(raw_err).strip()
            if "pytest failed" in err or "Smoke-тест" in err or "test_" in err:
                tasks_to_add.append(f"Проект: {proj_name} | Исправь падение тестов/проверки: {err[:260]}")
            else:
                tasks_to_add.append(f"Проект: {proj_name} | Исправь ошибку в файле: {err[:260]}")
        queue_dir = BASE_DIR.parent if (BASE_DIR.parent / "tasks.txt").exists() else BASE_DIR
        added = append_unique_tasks(queue_dir, tasks_to_add)
        if added > 0:
            STATE["idle_paused"] = False
            STATE["paused"] = False
            _wake_autopilot_bg()
            log(f"🛠️ Watcher поставил {added} задач(и) автопочинки для {proj_name} и разбудил конвейер")
    except Exception:
        pass


def diagnose_stall_reason(max_age_sec: int = 120) -> str:
    import re
    import urllib.request

    if (BASE_DIR / "STOP.flag").exists():
        return "Активен файл STOP.flag (ручной стоп)."

    now = datetime.now()
    now_ts = now.timestamp()

    for log_name in ("crash_log.txt", "boot_crash.log", "autopilot.log", "run.log"):
        lf = BASE_DIR / log_name
        if not lf.exists():
            continue
        try:
            # 1. Игнорируем файлы, которые не менялись дольше max_age_sec
            if (now_ts - lf.stat().st_mtime) > max_age_sec:
                continue
            tail = lf.read_text("utf-8", errors="ignore").splitlines()[-25:]
        except Exception:
            continue

        for line in reversed(tail):
            # 2. Если в строке есть [HH:MM:SS], проверяем, что запись свежая
            m = re.match(r"^\[(\d{2}):(\d{2}):(\d{2})\]", line.strip())
            if m:
                hh, mm, ss = map(int, m.groups())
                line_dt = now.replace(hour=hh, minute=mm, second=ss, microsecond=0)
                age = (now - line_dt).total_seconds()
                if age < -43200:  # переход через полночь
                    age += 86400
                if age > max_age_sec or age < -10:
                    continue

            if any(k in line for k in ("SyntaxError", "Traceback", "ValueError", "ImportError", "NameError", "IndentationError")):
                return f"Сбой в {log_name}: {line.strip()[:160]}"

    try:
        raw = urllib.request.urlopen("http://localhost:8765/api/state", timeout=2).read().decode("utf-8")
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
                "http://localhost:8765",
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

def safe_print(*args: object, **kwargs: object) -> None:
    kwargs.setdefault("flush", True)
    try:
        print(*args, **kwargs)
    except OSError:
        pass


def watch_loop() -> None:
    _rotate_run_log()
    safe_print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔍 Task Watcher запущен по конфигу {CONFIG_FILE.name}")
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
                safe_print(
                    f"[{ts}] {status_icon} [{pname}] В очереди: {t['pending']}, "
                    f"Готово: {t['done']}, Провалено: {t['failed']} | "
                    f"Проверено .py: {v['checked_py']}{extra}",
                )
                for err in v.get("syntax_errors") or []:
                    safe_print(f"[{ts}] ❌ [{pname}] AST/Синтаксис -> {err}")
                for sf in smoke_fails:
                    safe_print(
                        f"[{ts}] ❌ [{pname}] Smoke-тест {sf.get('script')} (код {sf.get('code')}): {sf.get('tail')}",
                    )
        except Exception as e:
            import traceback
            safe_print(f"[WATCHER] Ошибка цикла проверки: {e}\n{traceback.format_exc()}")
        time.sleep(interval)


if __name__ == "__main__":
    if "--once" in sys.argv:
        res = scan_once()
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        watch_loop()
