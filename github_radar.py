from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from storage import init_db, upsert_lead

DEFAULT_TOPICS = ["fastapi", "llm-agent", "ai-automation", "python-backend"]
GH_API_BASE = "https://" + "api" + ".github" + ".com"
TOKEN_KEYS = ("GITHUB_TOKEN", "GH_TOKEN")
LOG_FILE = Path(r"C:\Projects\lead_radar\logs\scan_debug.log")

STOP_ORGS = (
    "university", "college", "student", "school", "institute", "academy",
    "google", "microsoft", "oracle", "meta", "facebook", "amazon", "aws",
    "netflix", "databricks", "alibaba", "tongyi", "tencent", "baidu",
    "bytedance", "openai", "anthropic", "telecom", "solarwinds", "ibm",
    "intel", "nvidia", "cisco", "apple", "huawei", "xiaomi", "deepseek",
)
BOT_LOGINS = {"claude", "codex", "actions-user", "dependabot", "renovate", "github-actions"}
BAD_EMAIL_PARTS = ("noreply", "actions@github.com", "example.com")
EDU_DOMAINS = (".edu", ".ac.")

def log_debug(msg: str) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

def _load_env_token() -> str:
    here = Path(__file__).resolve().parent
    candidates = [
        here / ".env",
        Path(r"C:\Projects\lead_radar\.env"),
        Path(r"C:\Projects\.env"),
        Path(r"C:\Projects\ai_helper\.env"),
        here.parent / ".env",
        Path.cwd() / ".env",
    ]
    seen: set[Path] = set()
    for env_f in candidates:
        if env_f in seen or not env_f.exists():
            continue
        seen.add(env_f)
        for ln in env_f.read_text("utf-8", errors="ignore").splitlines():
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            for key in TOKEN_KEYS:
                if s.startswith(f"{key}="):
                    val = s.split("=", 1)[1].strip().strip('"').strip("'")
                    if val:
                        return val
    return ""

def get_github_token(explicit_token: str | None = None) -> str:
    if explicit_token is not None and explicit_token.strip():
        return explicit_token.strip()
    for key in TOKEN_KEYS:
        val = (os.getenv(key) or "").strip()
        if val:
            return val
    return _load_env_token().strip()

def _gh_request(endpoint: str, token: str = "") -> tuple[dict[str, Any] | list[Any] | None, str]:
    url = f"{GH_API_BASE}{endpoint}"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "LeadRadar-Scanner/3.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8")), ""
    except urllib.error.HTTPError as exc:
        if token and exc.code in (401, 403, 404):
            return _gh_request(endpoint, "")
        rem = exc.headers.get("X-RateLimit-Remaining", "?")
        lim = exc.headers.get("X-RateLimit-Limit", "?")
        return None, f"HTTP {exc.code} ({exc.reason}), remaining={rem}/{lim}"
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"

def get_rate_limit(token: str | None = None) -> dict[str, Any]:
    gh_token = get_github_token(token)
    data, err = _gh_request("/rate_limit", gh_token)
    if not isinstance(data, dict):
        return {"ok": False, "has_token": bool(gh_token), "limit": 0, "remaining": 0, "error": err}
    resources = data.get("resources") or {}
    core = resources.get("core") or data.get("rate") or {}
    search = resources.get("search") or {}
    return {
        "ok": True,
        "has_token": bool(gh_token),
        "limit": int(core.get("limit", 0)),
        "remaining": int(core.get("remaining", 0)),
        "search_limit": int(search.get("limit", 0)),
        "search_remaining": int(search.get("remaining", 0)),
    }

def _is_valid_email(mail: str) -> bool:
    low = mail.strip().lower()
    if not low or "@" not in low:
        return False
    if any(bad in low for bad in BAD_EMAIL_PARTS):
        return False
    domain = low.split("@", 1)[1]
    return not any(domain.endswith(ext) or ext in domain for ext in EDU_DOMAINS)

def _find_commit_email(owner: str, repo: str, login: str, token: str) -> str:
    commits, _ = _gh_request(f"/repos/{owner}/{repo}/commits?author={login}&per_page=3", token)
    if not isinstance(commits, list):
        return ""
    for cm in commits:
        author = ((cm.get("commit") or {}).get("author") or {})
        mail = (author.get("email") or "").strip()
        if _is_valid_email(mail):
            return mail
    return ""

def _is_blocked_org_or_bot(login: str, name: str, company: str, bio: str) -> bool:
    low_login = login.lower()
    if low_login in BOT_LOGINS or low_login.endswith("[bot]") or low_login.endswith("-bot"):
        return True
    if name.strip().lower() in BOT_LOGINS:
        return True
    blob = f"{company} {bio} {login}".lower()
    return any(stop in blob for stop in STOP_ORGS)

def scan_github_leads(
    topics: list[str] | None = None,
    pushed_after: str = "2026-01-01",
    per_topic: int = 20,
    token: str | None = None,
) -> dict[str, Any]:
    init_db()
    active_topics = [t.strip() for t in (topics or DEFAULT_TOPICS) if t.strip()]
    gh_token = get_github_token(token)
    log_debug(f"=== FAST SCAN START === topics={active_topics} stars=5..2500 workers=10")

    repo_tasks: list[tuple[str, str, str]] = []
    seen_repos: set[str] = set()
    scanned_repos = 0
    last_error = ""

    for idx, topic in enumerate(active_topics):
        if idx > 0:
            time.sleep(2.1)
        q = urllib.parse.quote(f"{topic} language:Python stars:5..2500 pushed:>{pushed_after}")
        search_res, err = _gh_request(f"/search/repositories?q={q}&sort=updated&per_page={per_topic}", gh_token)
        if err:
            last_error = err
            if any(code in err for code in ("HTTP 401", "HTTP 403", "HTTP 429")):
                break
            continue
        if not isinstance(search_res, dict):
            continue
        for repo in search_res.get("items") or []:
            owner_login = ((repo.get("owner") or {}).get("login") or "").strip()
            repo_name = (repo.get("name") or "").strip()
            full = f"{owner_login}/{repo_name}".lower()
            if owner_login and repo_name and full not in seen_repos:
                seen_repos.add(full)
                repo_tasks.append((topic, owner_login, repo_name))

    scanned_repos = len(repo_tasks)
    lock = threading.Lock()
    seen_users: set[str] = set()
    added_count = 0
    updated_count = 0

    def _process_repo(task: tuple[str, str, str]) -> None:
        nonlocal added_count, updated_count
        topic, owner_login, repo_name = task
        contribs, _ = _gh_request(f"/repos/{owner_login}/{repo_name}/contributors?per_page=2", gh_token)
        if not isinstance(contribs, list):
            return
        for item in contribs[:2]:
            login = (item.get("login") or "").strip()
            if not login or item.get("type") != "User":
                continue
            with lock:
                if login in seen_users:
                    continue
                seen_users.add(login)

            profile, _ = _gh_request(f"/users/{login}", gh_token)
            if not isinstance(profile, dict):
                continue

            name = (profile.get("name") or login).strip()
            company = (profile.get("company") or owner_login).strip().lstrip("@")
            bio = (profile.get("bio") or "").strip()
            if _is_blocked_org_or_bot(login, name, company, bio):
                continue

            raw_email = (profile.get("email") or "").strip()
            email = raw_email if _is_valid_email(raw_email) else ""
            if not email:
                email = _find_commit_email(owner_login, repo_name, login, gh_token)

            twitter_user = (profile.get("twitter_username") or "").strip().lstrip("@")
            twitter_url = f"https://x.com{twitter_user}" if twitter_user else ""
            blog = (profile.get("blog") or "").strip()
            github_url = (profile.get("html_url") or f"https://github.com{login}").strip()

            if not (email or twitter_url or blog):
                continue

            with lock:
                _, is_new = upsert_lead({
                    "company": company,
                    "repo": repo_name,
                    "topic": topic,
                    "lead_name": name,
                    "email": email,
                    "twitter": twitter_url,
                    "website": blog,
                    "github": github_url,
                })
                if is_new:
                    added_count += 1
                else:
                    updated_count += 1

    if repo_tasks:
        with ThreadPoolExecutor(max_workers=10) as pool:
            futures = [pool.submit(_process_repo, t) for t in repo_tasks]
            for fut in as_completed(futures):
                try:
                    fut.result()
                except Exception as exc:
                    log_debug(f"Worker repo error: {exc}")

    log_debug(f"=== FAST SCAN DONE === repos={scanned_repos} users={len(seen_users)} added={added_count}")
    return {
        "added": added_count,
        "updated": updated_count,
        "scanned_repos": scanned_repos,
        "total_scanned_users": len(seen_users),
        "error": last_error,
    }
