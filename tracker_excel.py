import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

PROJECTS_ROOT = Path(r"C:\Projects")
TRACKER_DB = PROJECTS_ROOT / "tracker.db"
TRACKER_XLSX = PROJECTS_ROOT / "PROJECT_TRACKER.xlsx"
CRASH_LOG = Path(__file__).resolve().parent / "crash_log.txt"
DEPARTMENTS_FILE = Path(__file__).resolve().parent / "departments.json"

DEFAULT_DEPARTMENTS: dict[str, list[str]] = {
    "Minecraft TwilightFox": [
        "TwilightCoreEngine", "mc_server_launcher", "TwilightFox-Plugins", "TwilightBreweryAddon", "TwilightProfessions",
        "TwilightArtifacts", "TwilightRaces", "TwilightShop", "TwilightResourceWorld",
        "TwilightCrafts", "TwilightFurniture", "TwilightEvents", "TwilightHub",
    ],
    "Бизнес-отдел": ["lead_radar", "builders_parser", "wb_stocks_service", "Hunterjob", "my_bot", "сайт", "verblume-v2"],
    "Хелпер и Инфра": ["ai_helper", "Exchange"],
    "Игровой отдел": ["chaosvale", "chaosvale-3-ddddd", "chaosvaletest", "godot_souls", "Swordtest"],
}

DEPARTMENTS: dict[str, list[str]] = {}
DEPARTMENT_DIRS: dict[str, str] = {}
PROJECT_PATHS: dict[str, str] = {}

def _save_departments_store() -> None:
    payload = {
        "departments": {
            dept: {
                "root_dir": DEPARTMENT_DIRS.get(dept, str(PROJECTS_ROOT)),
                "projects": list(dict.fromkeys(projs)),
            }
            for dept, projs in DEPARTMENTS.items()
        },
        "project_paths": dict(PROJECT_PATHS),
    }
    try:
        DEPARTMENTS_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception:
        pass

def load_departments() -> dict[str, list[str]]:
    DEPARTMENTS.clear()
    DEPARTMENT_DIRS.clear()
    PROJECT_PATHS.clear()
    if not DEPARTMENTS_FILE.exists():
        for dept, projs in DEFAULT_DEPARTMENTS.items():
            DEPARTMENTS[dept] = list(projs)
            DEPARTMENT_DIRS[dept] = str(PROJECTS_ROOT)
        _save_departments_store()
        return DEPARTMENTS
    try:
        raw = json.loads(DEPARTMENTS_FILE.read_text(encoding="utf-8"))
        depts_raw = raw.get("departments", raw) if isinstance(raw, dict) else {}
        if isinstance(depts_raw, dict):
            for dept, info in depts_raw.items():
                if isinstance(info, list):
                    DEPARTMENTS[str(dept)] = [str(x) for x in info]
                    DEPARTMENT_DIRS[str(dept)] = str(PROJECTS_ROOT)
                elif isinstance(info, dict):
                    DEPARTMENTS[str(dept)] = [str(x) for x in info.get("projects", [])]
                    DEPARTMENT_DIRS[str(dept)] = str(info.get("root_dir") or PROJECTS_ROOT)
        paths_raw = raw.get("project_paths", {}) if isinstance(raw, dict) else {}
        if isinstance(paths_raw, dict):
            for k, v in paths_raw.items():
                PROJECT_PATHS[str(k)] = str(v)
    except Exception:
        for dept, projs in DEFAULT_DEPARTMENTS.items():
            DEPARTMENTS[dept] = list(projs)
            DEPARTMENT_DIRS[dept] = str(PROJECTS_ROOT)
    return DEPARTMENTS

def get_department_dir(dept: str) -> Path:
    raw = DEPARTMENT_DIRS.get(dept)
    return Path(raw) if raw else PROJECTS_ROOT

def get_project_path(project_name: str, dept: str | None = None) -> Path:
    if project_name in PROJECT_PATHS:
        return Path(PROJECT_PATHS[project_name])
    target_dept = dept or get_department(project_name)
    base = get_department_dir(target_dept)
    if (base / project_name).exists() or not (PROJECTS_ROOT / project_name).exists():
        return base / project_name
    return PROJECTS_ROOT / project_name

def add_department(name: str, root_dir: str | Path | None = None) -> bool:
    clean = str(name).strip()
    if not clean:
        return False
    if clean not in DEPARTMENTS:
        DEPARTMENTS[clean] = []
    DEPARTMENT_DIRS[clean] = str(Path(root_dir).resolve()) if root_dir else str(PROJECTS_ROOT)
    _save_departments_store()
    return True

def add_project_to_department(dept: str, project_path_or_name: str | Path, create_if_missing: bool = True) -> str:
    clean_dept = str(dept).strip()
    if clean_dept not in DEPARTMENTS:
        add_department(clean_dept)
    raw = str(project_path_or_name).strip()
    p = Path(raw)
    if p.is_absolute() or ("\\" in raw or "/" in raw):
        proj_dir = p.resolve()
        proj_name = proj_dir.name
    else:
        proj_name = p.name
        proj_dir = (get_department_dir(clean_dept) / proj_name).resolve()
    if create_if_missing:
        proj_dir.mkdir(parents=True, exist_ok=True)
        tasks_f = proj_dir / "tasks.txt"
        if not tasks_f.exists():
            tasks_f.write_text("", encoding="utf-8")
    if proj_name not in DEPARTMENTS[clean_dept]:
        DEPARTMENTS[clean_dept].append(proj_name)
    PROJECT_PATHS[proj_name] = str(proj_dir)
    _save_departments_store()
    return proj_name

load_departments()

def get_department(project_name: str) -> str:
    for dept, projects in DEPARTMENTS.items():
        if project_name in projects:
            return dept
    if project_name.startswith("Twilight") or project_name == "mc_server_launcher":
        return "Minecraft TwilightFox"
    return "Прочее"

def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(TRACKER_DB)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS task_history ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, department TEXT, project TEXT, "
        "task_text TEXT, status TEXT, started_at TEXT DEFAULT '', finished_at TEXT DEFAULT '', "
        "changed_files TEXT DEFAULT '', error_log TEXT DEFAULT '', UNIQUE(project, task_text))"
    )
    conn.commit()
    return conn

def record_task_event(project: str, task_text: str, status: str, started_at: str = "", finished_at: str = "", changed_files: str = "", error_log: str = "") -> None:
    dept = get_department(project)
    conn = _connect()
    cur = conn.cursor()
    cur.execute("SELECT id, started_at, changed_files, error_log FROM task_history WHERE project = ? AND task_text = ?", (project, task_text))
    row = cur.fetchone()
    if row:
        t_id, old_s, old_f, old_e = row
        cur.execute(
            "UPDATE task_history SET department=?, status=?, started_at=?, finished_at=?, changed_files=?, error_log=? WHERE id=?",
            (dept, status, started_at or old_s, finished_at, changed_files or old_f, error_log if error_log else ("" if status == "ГОТОВО" else old_e), t_id),
        )
    else:
        cur.execute(
            "INSERT INTO task_history (department, project, task_text, status, started_at, finished_at, changed_files, error_log) VALUES (?,?,?,?,?,?,?,?)",
            (dept, project, task_text, status, started_at, finished_at, changed_files, error_log),
        )
    conn.commit()
    conn.close()

def _parse_crash_logs() -> dict[str, list[str]]:
    logs: dict[str, list[str]] = {}
    if not CRASH_LOG.exists():
        return logs
    cur_p = "ai_helper"
    for line in CRASH_LOG.read_text("utf-8", errors="ignore").splitlines():
        m = re.search(r"\[([A-Za-z0-9_.-]+)\]\s*(?:Старт:|Автопереключение на проект:)", line)
        if m:
            cur_p = m.group(1)
        if any(k in line for k in ("❌", "⚠️", "💥", "Traceback", "Error", "Exception", "провалена", "Ошибка")):
            logs.setdefault(cur_p, []).append(line.strip())
    return logs

def sync_all_history() -> Path:
    conn = _connect()
    cur = conn.cursor()
    crashes = _parse_crash_logs()
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    skip = {"logs", "unpack", "static", "ready_plugins", "__", "gidhubhelper", "github.com"}
    active_keys: set[tuple[str, str]] = set()

    if PROJECTS_ROOT.exists():
        for d in sorted(PROJECTS_ROOT.iterdir()):
            if not d.is_dir() or d.name.startswith(".") or d.name in skip:
                continue
            base_proj, tf = d.name, d / "tasks.txt"
            if tf.exists():
                for raw in tf.read_text("utf-8", errors="ignore").splitlines():
                    line = raw.strip()
                    if not line or line.startswith("#"):
                        continue
                    st, err, task = "В ОЧЕРЕДИ", "", line
                    if line.startswith("[DONE]"):
                        st, task = "ГОТОВО", line[6:].strip()
                    elif line.startswith("[FAILED]"):
                        st, task = "ОШИБКА", line[8:].strip()
                        mr = re.search(r"\(([^()]+)\)\s*$", task)
                        if mr:
                            err, task = mr.group(1), task[:mr.start()].strip()
                    elif line.startswith("[SKIPPED]"):
                        st, task = "ПРОПУЩЕНО", line[9:].strip()

                    proj = base_proj
                    m_proj = re.match(r"^Проект\s*:\s*([A-Za-z0-9_.-]+)\s*\|\s*", task, re.IGNORECASE)
                    if m_proj:
                        proj = m_proj.group(1)
                    dept = get_department(proj)
                    if st == "В ОЧЕРЕДИ":
                        active_keys.add((proj, task))

                    if st == "ОШИБКА" and not err and proj in crashes:
                        err = " | ".join(crashes[proj][-2:])

                    cur.execute("SELECT id, error_log FROM task_history WHERE project=? AND task_text=?", (proj, task))
                    ex = cur.fetchone()
                    if ex:
                        cur.execute(
                            "UPDATE task_history SET department=?, status=?, error_log=?, finished_at=CASE WHEN ? IN ('ГОТОВО','ОШИБКА') AND finished_at='' THEN ? ELSE finished_at END WHERE id=?",
                            (dept, st, err or ex[1], st, now_s, ex[0]),
                        )
                    else:
                        fin = now_s if st in ("ГОТОВО", "ОШИБКА") else ""
                        cur.execute(
                            "INSERT INTO task_history (department, project, task_text, status, started_at, finished_at, changed_files, error_log) VALUES (?,?,?,?,?,?,?,?)",
                            (dept, proj, task, st, "", fin, "", err),
                        )

    for row_id, r_proj, r_task in cur.execute("SELECT id, project, task_text FROM task_history WHERE status='В ОЧЕРЕДИ'").fetchall():
        if (r_proj, r_task) not in active_keys:
            cur.execute(
                "UPDATE task_history SET status='ГОТОВО', finished_at=CASE WHEN finished_at='' THEN ? ELSE finished_at END WHERE id=?",
                (now_s, row_id),
            )

    conn.commit()
    conn.close()
    return TRACKER_DB

def export_tracker_excel(conn: sqlite3.Connection | None = None) -> Path:
    own = conn is None
    if own:
        conn = _connect()
    cur = conn.cursor()
    cur.execute("SELECT id, department, project, task_text, status, started_at, finished_at, changed_files, error_log FROM task_history ORDER BY id DESC")
    rows = cur.fetchall()

    wb = Workbook()
    ws = wb.active
    ws.title = "Все отделы"
    headers = ["ID", "Отдел", "Проект", "Задача", "Статус", "Старт", "Завершение", "Файлы", "Лог / Ошибка"]
    h_fill = PatternFill("solid", fgColor="1E293B")
    h_font = Font(color="FFFFFF", bold=True)
    fills = {"ГОТОВО": PatternFill("solid", fgColor="DCFCE7"), "ОШИБКА": PatternFill("solid", fgColor="FEE2E2")}
    w_fill = PatternFill("solid", fgColor="FEF9C3")

    def fill_sheet(sheet, data):
        sheet.append(headers)
        for c in sheet[1]:
            c.fill, c.font = h_fill, h_font
        for r in data:
            sheet.append(list(r))
            rf = fills.get(r[4], w_fill)
            for c in sheet[sheet.max_row]:
                c.fill = rf
                c.alignment = Alignment(vertical="top", wrap_text=True)
        for i, w in enumerate([6, 22, 22, 48, 12, 16, 16, 24, 44], 1):
            sheet.column_dimensions[sheet.cell(1, i).column_letter].width = w

    fill_sheet(ws, rows)
    for dept_name in DEPARTMENTS:
        fill_sheet(wb.create_sheet(dept_name[:31]), [r for r in rows if r[1] == dept_name])

    try:
        wb.save(TRACKER_XLSX)
    except PermissionError:
        wb.save(PROJECTS_ROOT / f"PROJECT_TRACKER_{datetime.now().strftime('%H%M%S')}.xlsx")
    if own:
        conn.close()
    return TRACKER_XLSX

def get_project_records(project: str, include_all: bool = False) -> list[tuple]:
    conn = _connect()
    cur = conn.cursor()
    if include_all:
        cur.execute("SELECT MAX(id), status, task_text, started_at, finished_at, changed_files, error_log FROM task_history GROUP BY trim(task_text) ORDER BY MAX(id) DESC")
    else:
        cur.execute("SELECT id, status, task_text, started_at, finished_at, changed_files, error_log FROM task_history WHERE project=? ORDER BY id DESC", (project,))
    res = cur.fetchall()
    conn.close()
    return res

def _strip_task_prefix(line: str) -> str:
    s = line.strip()
    for pfx in ("[DONE]", "[FAILED]", "[SKIPPED]"):
        if s.startswith(pfx):
            s = s[len(pfx):].strip()
            if pfx == "[FAILED]":
                s = re.sub(r"\s*\([^()]+\)\s*$", "", s).strip()
            return s
    return s

def _resolve_task_targets(project: str, clean_task: str) -> tuple[str, set[Path]]:
    m_proj = re.match(r"^Проект\s*:\s*([A-Za-z0-9_.-]+)\s*\|\s*", clean_task, re.IGNORECASE)
    real_proj = m_proj.group(1) if m_proj else project
    targets = {
        PROJECTS_ROOT / project / "tasks.txt",
        PROJECTS_ROOT / real_proj / "tasks.txt",
        PROJECTS_ROOT / "ai_helper" / "tasks.txt",
    }
    return real_proj, targets

def delete_task_record(project: str, task_text: str) -> None:
    clean = task_text.strip()
    real_proj, targets = _resolve_task_targets(project, clean)
    for tf in targets:
        if tf.exists():
            lines = tf.read_text("utf-8", errors="ignore").splitlines()
            new_lines = [ln for ln in lines if _strip_task_prefix(ln) != clean]
            tf.write_text("\n".join(new_lines) + ("\n" if new_lines else ""), encoding="utf-8")
    conn = _connect()
    conn.execute("DELETE FROM task_history WHERE task_text=? AND project IN (?, ?, 'ai_helper')", (clean, project, real_proj))
    conn.commit()
    conn.close()

def reset_task_record(project: str, task_text: str) -> None:
    clean = task_text.strip()
    real_proj, targets = _resolve_task_targets(project, clean)
    queued_line = clean if clean.lower().startswith("проект:") else f"Проект: {real_proj} | {clean}"
    clean_norm = re.sub(r"\s+", " ", clean.lower())
    queued_norm = re.sub(r"\s+", " ", queued_line.lower())
    for tf in targets:
        if not tf.exists():
            continue
        lines = tf.read_text("utf-8", errors="ignore").splitlines()
        filtered = [
            ln for ln in lines
            if re.sub(r"\s+", " ", _strip_task_prefix(ln).lower()) not in (clean_norm, queued_norm)
        ]
        if len(filtered) != len(lines):
            tf.write_text("\n".join(filtered) + ("\n" if filtered else ""), encoding="utf-8")
    unified_tf = PROJECTS_ROOT / "ai_helper" / "tasks.txt"
    unified_tf.parent.mkdir(parents=True, exist_ok=True)
    old = unified_tf.read_text("utf-8", errors="ignore") if unified_tf.exists() else ""
    prefix = "\n" if old and not old.endswith("\n") else ""
    unified_tf.write_text(old + prefix + queued_line + "\n", encoding="utf-8")
    helper_dir = Path(__file__).resolve().parent
    for flag_name in ("STOP.flag", "PAUSE.flag", "pause.flag"):
        flag_path = helper_dir / flag_name
        if flag_path.exists():
            try:
                flag_path.unlink()
            except Exception:
                pass
    conn = _connect()
    conn.execute(
        "UPDATE task_history SET status='В ОЧЕРЕДИ', started_at='', finished_at='', error_log='' WHERE task_text IN (?, ?) AND project IN (?, ?, 'ai_helper')",
        (clean, queued_line, project, real_proj),
    )
    conn.commit()
    conn.close()

if __name__ == "__main__":
    print("OK:", sync_all_history())
