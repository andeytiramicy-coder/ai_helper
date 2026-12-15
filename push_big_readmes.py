import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Projects")
LOG_FILE = Path(__file__).resolve().parent / "push_big.log"

def run_git(repo: Path, args: list[str]) -> tuple[int, str]:
    res = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (res.stdout + "\n" + res.stderr).strip()
    return res.returncode, out

def push_all() -> None:
    lines: list[str] = []
    if not BASE_DIR.exists():
        LOG_FILE.write_text(f"ERROR: {BASE_DIR} not found\n", encoding="utf-8")
        return
    repos = sorted([p for p in BASE_DIR.iterdir() if p.is_dir() and (p / ".git").exists() and (p / "README.md").exists()])
    for repo in repos:
        run_git(repo, ["add", "README.md"])
        c_code, c_out = run_git(repo, ["commit", "-m", "docs: comprehensive English README"])
        p_code, p_out = run_git(repo, ["push", "-u", "origin", "HEAD", "--force"])
        status = "OK" if p_code == 0 else f"ERR({p_code})"
        msg = (p_out or c_out).splitlines()[-1] if (p_out or c_out) else "done"
        entry = f"[{status}] {repo.name} (commit={c_code}, push={p_code}): {msg}"
        lines.append(entry)
        print(entry)
    LOG_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")

push_all()
