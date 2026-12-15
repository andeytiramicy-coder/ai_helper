import os
import subprocess
from pathlib import Path
from _repo_meta_12 import PROFILE_BIO, PROFILE_README, build_all_meta

ROOT = Path(r"C:\Projects")
GH_USER = "andeytiramicy-coder"
NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _run(cmd: list[str], cwd: Path | None = None, timeout: int = 30) -> subprocess.CompletedProcess:
    si = subprocess.STARTUPINFO() if os.name == "nt" else None
    if si is not None:
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=NO_WIN,
        startupinfo=si,
    )


def update_profile_and_bio() -> None:
    _run(["gh", "api", "-X", "PATCH", "/user", "-f", f"bio={PROFILE_BIO}"], timeout=20)
    prof_dir = ROOT / GH_USER
    prof_dir.mkdir(parents=True, exist_ok=True)
    (prof_dir / "README.md").write_text(PROFILE_README, encoding="utf-8")
    if not (prof_dir / ".git").exists():
        _run(["git", "init"], cwd=prof_dir)
        _run(["git", "branch", "-M", "main"], cwd=prof_dir)
        _run(["gh", "repo", "create", f"{GH_USER}/{GH_USER}", "--public"], cwd=prof_dir, timeout=20)
        _run(["git", "remote", "add", "origin", f"https://github.com{GH_USER}/{GH_USER}.git"], cwd=prof_dir)
    _run(["git", "add", "README.md"], cwd=prof_dir)
    if _run(["git", "status", "--porcelain"], cwd=prof_dir).stdout.strip():
        _run(["git", "commit", "-m", "docs: update developer profile README"], cwd=prof_dir)
    res = _run(["git", "push", "-u", "origin", "main"], cwd=prof_dir, timeout=30)
    print("Profile Bio & README:", "OK" if res.returncode == 0 else (res.stderr or res.stdout).strip()[:100])


def sync_github_metadata(repo: str, desc: str, topics: list[str]) -> tuple[bool, str]:
    cur = _run(["gh", "repo", "view", f"{GH_USER}/{repo}", "--json", "repositoryTopics", "-q", ".repositoryTopics[].name"])
    old_topics = [t.strip() for t in cur.stdout.splitlines() if t.strip()]
    cmd = ["gh", "repo", "edit", f"{GH_USER}/{repo}", "--description", desc]
    for t in old_topics:
        if t not in topics:
            cmd += ["--remove-topic", t]
    for t in topics:
        cmd += ["--add-topic", t]
    res = _run(cmd, timeout=25)
    return res.returncode == 0, ("meta OK" if res.returncode == 0 else (res.stderr or res.stdout).strip()[:110])


def sync_local_and_push(repo: str, meta: dict) -> str:
    proj = ROOT / repo
    if not proj.exists() or not proj.is_dir():
        return f"WARN [{repo}] folder not found"
    (proj / "README.md").write_text(meta["readme_en"], encoding="utf-8")
    (proj / "README.ru.md").write_text(meta["readme_ru"], encoding="utf-8")
    if not (proj / ".git").exists():
        _run(["git", "init"], cwd=proj)
        _run(["git", "branch", "-M", "main"], cwd=proj)
    remote_url = f"https://github.com{GH_USER}/{repo}.git"
    cur_origin = _run(["git", "remote", "get-url", "origin"], cwd=proj)
    if cur_origin.returncode != 0:
        _run(["git", "remote", "add", "origin", remote_url], cwd=proj)
    elif cur_origin.stdout.strip() != remote_url:
        _run(["git", "remote", "set-url", "origin", remote_url], cwd=proj)
    _run(["git", "add", "README.md", "README.ru.md"], cwd=proj)
    if _run(["git", "status", "--porcelain"], cwd=proj).stdout.strip():
        cm = _run(["git", "commit", "-m", "docs: polish English README for international showcase"], cwd=proj)
        if cm.returncode != 0:
            return f"ERR [{repo}] commit: {(cm.stderr or cm.stdout).strip()[:100]}"
    br = _run(["git", "branch", "--show-current"], cwd=proj).stdout.strip() or "main"
    push = _run(["git", "push", "-u", "origin", br], cwd=proj, timeout=35)
    return f"OK [{repo}] Push ({br})" if push.returncode == 0 else f"WARN [{repo}] push: {(push.stderr or push.stdout).strip()[:100]}"


def main() -> None:
    update_profile_and_bio()
    repos_meta = build_all_meta()
    for repo, meta in repos_meta.items():
        ok_gh, gh_msg = sync_github_metadata(repo, meta["description"], meta["topics"])
        git_msg = sync_local_and_push(repo, meta)
        print(f"{'OK' if ok_gh else 'WARN'} {repo}: {gh_msg} | {git_msg}")


if __name__ == "__main__":
    main()
