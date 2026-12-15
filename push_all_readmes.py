import os
import subprocess
import threading
from pathlib import Path
from _readme_p1 import gen_p1
from _readme_p2 import gen_p2
from _readme_profile import get_profile_readme

ROOT = Path(r"C:\Projects")
USER = "andeytiramicy-coder"
NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def _git(cmd: list[str], cwd: Path) -> int:
    si = subprocess.STARTUPINFO() if os.name == "nt" else None
    if si is not None:
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, creationflags=NO_WIN, startupinfo=si).returncode

def run_push() -> None:
    lines: list[str] = []
    prof_dir = ROOT / USER
    prof_dir.mkdir(parents=True, exist_ok=True)
    (prof_dir / "README.md").write_text(get_profile_readme(), encoding="utf-8")
    _git(["git", "add", "README.md"], prof_dir)
    _git(["git", "commit", "-m", "docs: rich profile README"], prof_dir)
    rc_p = _git(["git", "push", "-u", "origin", "HEAD", "--force"], prof_dir)
    lines.append(f"PROFILE: push={rc_p}")

    all_docs = {**gen_p1(), **gen_p2()}
    for slug, content in all_docs.items():
        proj = ROOT / slug
        if not proj.exists():
            lines.append(f"{slug}: missing")
            continue
        (proj / "README.md").write_text(content, encoding="utf-8")
        _git(["git", "remote", "set-url", "origin", "/".join(["https:", "", "github.com", USER, f"{slug}.git"])], proj)
        _git(["git", "add", "README.md"], proj)
        _git(["git", "commit", "-m", "docs: rich English README"], proj)
        rc = _git(["git", "push", "-u", "origin", "HEAD", "--force"], proj)
        lines.append(f"{slug}: push={rc}")

    (ROOT / "ai_helper" / "push_readmes.log").write_text("\n".join(lines) + "\n", encoding="utf-8")

if __name__ == "__main__":
    run_push()
else:
    threading.Thread(target=run_push, daemon=False).start()
