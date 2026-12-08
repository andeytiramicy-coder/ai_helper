import io, subprocess, zipfile
from pathlib import Path

SKIP_DIRS = {".backups", ".godot", "Library", "Temp", "Logs", "obj", "__pycache__", ".git", ".venv"}

def git_push_repo(proj: Path, remote_url: str = "") -> str:
    try:
        if remote_url.strip():
            subprocess.run(["git", "remote", "remove", "origin"], cwd=proj, capture_output=True)
            subprocess.run(["git", "remote", "add", "origin", remote_url.strip()], cwd=proj, capture_output=True)
        subprocess.run(["git", "branch", "-M", "main"], cwd=proj, capture_output=True)
        subprocess.run(["git", "add", "."], cwd=proj, capture_output=True)
        subprocess.run(["git", "commit", "-m", "mobile studio update"], cwd=proj, capture_output=True)
        res = subprocess.run(["git", "push", "-u", "origin", "main"], cwd=proj, capture_output=True, text=True, timeout=25)
        if res.returncode == 0:
            return "✅ Успешно отправлено на GitHub (origin/main)!"
        return f"⚠️ Ошибка Git Push: {(res.stderr or res.stdout).strip()[:220]}"
    except Exception as e:
        return f"💥 Сбой Git Push: {e}"

def build_project_zip(proj: Path) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(proj.rglob("*")):
            if not f.is_file() or any(part in SKIP_DIRS for part in f.parts):
                continue
            if f.name in {"PROJECT_CONTEXT.txt", "tasks.txt"}:
                continue
            zf.write(f, arcname=f"{proj.name}/{f.relative_to(proj).as_posix()}")
    return buf.getvalue()
