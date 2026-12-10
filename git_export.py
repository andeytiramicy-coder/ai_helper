import io
import subprocess
import zipfile
from pathlib import Path

SKIP_DIRS = {".backups", ".godot", "Library", "Temp", "Logs", "obj", "__pycache__", ".venv", "venv", "logs", "reports", ".git", ".idea", ".vscode", ".gradle", "build", "target", "out"}
SKIP_FILES = {"PROJECT_CONTEXT.txt", "tasks.txt", ".env", "all_code.txt", "ALL_CODE.txt", "study_code.txt", "xyita.html", "affff.html"}
IGNORE_PROJECTS = {"logs", "unpack", "Работа", ".vscode", ".venv", "venv", "gidhubhelper", "github.com", "static"}


def _ensure_gitignore(proj: Path) -> None:
    gi = proj / ".gitignore"
    required = [
        ".env",
        ".venv/",
        "venv/",
        "__pycache__/",
        ".backups/",
        "logs/",
        "reports/",
        "tasks.txt",
        "PROJECT_CONTEXT.txt",
        "*.zip",
        "*.uid",
        "*.bak",
        "*.db",
        ".gradle/",
        "build/",
        "target/",
        "out/",
        "all_code.txt",
        "ALL_CODE.txt",
        "study_code.txt",
        "xyita.html",
        "affff.html",
    ]
    existing = gi.read_text("utf-8").splitlines() if gi.exists() else []
    merged = list(existing)
    for item in required:
        if item not in merged:
            merged.append(item)
    gi.write_text("\n".join(merged).strip() + "\n", encoding="utf-8")


def _build_ascii_tree(root: Path, prefix: str = "") -> list[str]:
    entries = sorted(
        [
            p
            for p in root.iterdir()
            if p.name not in SKIP_DIRS
            and p.name not in SKIP_FILES
            and not p.name.startswith(".")
            and p.suffix not in {".zip", ".bak", ".uid", ".db"}
        ],
        key=lambda p: (p.is_file(), p.name.lower()),
    )
    lines: list[str] = []
    for i, entry in enumerate(entries):
        is_last = i == len(entries) - 1
        conn = "└── " if is_last else "├── "
        lines.append(f"{prefix}{conn}{entry.name}{'/' if entry.is_dir() else ''}")
        if entry.is_dir():
            ext = "    " if is_last else "│   "
            lines.extend(_build_ascii_tree(entry, prefix + ext))
    return lines


def _update_readme_architecture(proj: Path) -> None:
    tree_lines = [f"{proj.name}/"] + _build_ascii_tree(proj)
    arch_block = "## 📂 Архитектура проекта\n\n```text\n" + "\n".join(tree_lines) + "\n```\n"
    rm = proj / "README.md"
    if rm.exists():
        txt = rm.read_text("utf-8", errors="ignore")
        if "## 📂 Архитектура проекта" in txt:
            head = txt.split("## 📂 Архитектура проекта")[0].rstrip()
            rm.write_text(head + "\n\n" + arch_block, encoding="utf-8")
        else:
            rm.write_text(txt.rstrip() + "\n\n" + arch_block, encoding="utf-8")
    else:
        if (proj / "project.godot").exists():
            stack = "Godot 4 • GDScript"
        elif (proj / "build.gradle").exists() or (proj / "build.gradle.kts").exists() or (proj / "pom.xml").exists():
            stack = "Java 21 • Minecraft Plugin"
        else:
            stack = "Python 3.11+"
        rm.write_text(f"# {proj.name}\n\n**Стек:** `{stack}`\n\n{arch_block}", encoding="utf-8")


def git_push_repo(proj: Path, remote_url: str = "") -> str:
    try:
        if not (proj / ".git").exists():
            subprocess.run(["git", "init"], cwd=proj, capture_output=True)
        _ensure_gitignore(proj)
        _update_readme_architecture(proj)

        br_res = subprocess.run(["git", "branch", "--show-current"], cwd=proj, capture_output=True, text=True)
        branch = br_res.stdout.strip() or "main"
        if not br_res.stdout.strip():
            subprocess.run(["git", "branch", "-M", branch], cwd=proj, capture_output=True)

        subprocess.run(["git", "add", "-A"], cwd=proj, capture_output=True)
        st_res = subprocess.run(["git", "status", "--porcelain"], cwd=proj, capture_output=True, text=True)
        if st_res.stdout.strip():
            cm_res = subprocess.run(["git", "commit", "-m", "feat: project update"], cwd=proj, capture_output=True, text=True)
            if cm_res.returncode != 0:
                return f"⚠️ [{proj.name}] Ошибка Git Commit: {(cm_res.stderr or cm_res.stdout).strip()[:160]}"

        if remote_url.strip():
            subprocess.run(["git", "remote", "remove", "origin"], cwd=proj, capture_output=True)
            subprocess.run(["git", "remote", "add", "origin", remote_url.strip()], cwd=proj, capture_output=True)

        has_origin = subprocess.run(["git", "remote", "get-url", "origin"], cwd=proj, capture_output=True).returncode == 0
        if not has_origin:
            return f"✅ [{proj.name}] Локальный commit готов (ветка {branch}, не привязан origin)"

        pull_res = subprocess.run(["git", "pull", "--rebase", "origin", branch], cwd=proj, capture_output=True, text=True, timeout=25)
        if pull_res.returncode != 0 and "couldn't find remote ref" not in (pull_res.stderr or "").lower():
            subprocess.run(["git", "rebase", "--abort"], cwd=proj, capture_output=True)

        res = subprocess.run(["git", "push", "-u", "origin", branch], cwd=proj, capture_output=True, text=True, timeout=25)
        if res.returncode == 0:
            _sync_github_meta(proj)
            return f"✅ [{proj.name}] Закоммичено и отправлено на GitHub ({branch})!"
        return f"⚠️ [{proj.name}] Ошибка Git Push ({branch}): {(res.stderr or res.stdout).strip()[:160]}"
    except Exception as e:
        return f"💥 [{proj.name}] Сбой Git: {e}"


def git_push_all_projects(root_dir: Path) -> str:
    if not root_dir.exists():
        return "❌ Папка проектов не найдена"
    results = []
    for d in sorted(root_dir.iterdir()):
        if d.is_dir() and d.name not in IGNORE_PROJECTS and not d.name.startswith("."):
            results.append(git_push_repo(d))
    return " | ".join(results) if results else "Нет проектов для синхронизации"


def _sync_github_meta(proj: Path) -> None:
    try:
        rm = proj / "README.md"
        desc = ""
        if rm.exists():
            for line in rm.read_text("utf-8", errors="ignore").splitlines():
                s = line.strip()
                if s and not s.startswith(("#", "-", "*", "`", "|", ">", "!")):
                    desc = s[:240]
                    break
        if (proj / "project.godot").exists():
            topics = ["godot", "gdscript", "gamedev"]
        elif (proj / "build.gradle").exists() or (proj / "build.gradle.kts").exists() or (proj / "pom.xml").exists():
            topics = ["java", "minecraft", "paper-plugin"]
        else:
            topics = ["python", "automation"]
        cmd = ["gh", "repo", "edit"]
        if desc:
            cmd += ["--description", desc]
        for t in topics:
            cmd += ["--add-topic", t]
        subprocess.run(cmd, cwd=proj, capture_output=True, timeout=15)
    except Exception:
        pass


def build_project_zip(proj: Path) -> bytes:
    submit_name = f"{proj.name}_submit.zip"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(proj.rglob("*")):
            if not f.is_file() or any(part in SKIP_DIRS for part in f.parts):
                continue
            if f.name in SKIP_FILES or f.name == submit_name or f.suffix == ".zip":
                continue
            zf.write(f, arcname=f"{proj.name}/{f.relative_to(proj).as_posix()}")
    data = buf.getvalue()
    (proj / submit_name).write_bytes(data)
    return data
