from pathlib import Path
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from storage import init_db, upsert_lead

DEFAULT_TOPICS = ["fastapi", "llm-agent", "ai-automation", "python-backend"]
GH_API_BASE = "https://github.com"
TOKEN_KEYS = ("GITHUB_TOKEN", "GH_TOKEN")

def _load_env_token() -> str:
    here = Path(__file__).resolve().parent
    candidates = [
        here / ".env",
        here.parent / ".env",
        here.parent / "ai_helper" / ".env",
        Path(r"C:\Projects\.env"),
        Path(r"C:\Projects\ai_helper\.env"),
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
        "User-Agent": "LeadRadar-Scanner/2.3",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8")), ""
    except urllib.error.HTTPError as exc:
        rem = exc.headers.get("X-RateLimit-Remaining", "?")
        lim = exc.headers.get("X-RateLimit-Limit", "?")
        reset = exc.headers.get("X-RateLimit-Reset", "?")
        err_msg = f"HTTP {exc.code} ({exc.reason}), remaining={rem}/{lim}, token={'set' if token else 'MISSING'}"
        print(f"[WARN] GitHub API {url} | {err_msg}, reset={reset}", flush=True)
        return None, err_msg
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}"
        print(f"[WARN] GitHub API {url}: {err_msg}", flush=True)
        return None, err_msg

def get_rate_limit(token: str | None = None) -> dict[str, Any]:
    gh_token = get_github_token(token)
    data, err = _gh_request("/rate_limit", gh_token)
    if not isinstance(data, dict):
        return {
            "ok": False,
            "has_token": bool(gh_token),
            "limit": 0,
            "remaining": 0,
            "used": 0,
            "reset": 0,
            "error": err,
        }
    resources = data.get("resources") or {}
    core = resources.get("core") or data.get("rate") or {}
    search = resources.get("search") or {}
    return {
        "ok": True,
        "has_token": bool(gh_token),
        "limit": int(core.get("limit", 0)),
        "remaining": int(core.get("remaining", 0)),
        "used": int(core.get("used", 0)),
        "reset": int(core.get("reset", 0)),
        "search_limit": int(search.get("limit", 0)),
        "search_remaining": int(search.get("remaining", 0)),
    }

def _find_commit_email(owner: str, repo: str, login: str, token: str) -> str:
    commits, _ = _gh_request(f"/repos/{owner}/{repo}/commits?author={login}&per_page=3", token)
    if not isinstance(commits, list):
        return ""
    for cm in commits:
        author = ((cm.get("commit") or {}).get("author") or {})
        mail = (author.get("email") or "").strip()
        if mail and "https://github.com" not in mail.lower():
            return mail
    return ""

def scan_github_leads(
    topics: list[str] | None = None,
    pushed_after: str = "2026-01-01",
    per_topic: int = 20,
    token: str | None = None,
) -> dict[str, Any]:
    init_db()
    active_topics = [t.strip() for t in (topics or DEFAULT_TOPICS) if t.strip()]
    gh_token = get_github_token(token)

    seen_users: set[str] = set()
    added_count = 0
    updated_count = 0
    scanned_repos = 0
    last_error = ""

    for idx, topic in enumerate(active_topics):
        if idx > 0:
            time.sleep(2.1)
        q = urllib.parse.quote(f"{topic} language:Python stars:>=5 pushed:>{pushed_after}")
        search_res, err = _gh_request(f"/search/repositories?q={q}&sort=updated&per_page={per_topic}", gh_token)
        if err:
            last_error = err
            if any(code in err for code in ("HTTP 401", "HTTP 403", "HTTP 429")):
                break
            continue
        if not isinstance(search_res, dict):
            continue

        items = search_res.get("items") or []
        scanned_repos += len(items)

        for repo in items:
            owner = repo.get("owner") or {}
            owner_login = (owner.get("login") or "").strip()
            repo_name = (repo.get("name") or "").strip()
            if not owner_login or not repo_name:
                continue

            contribs, c_err = _gh_request(f"/repos/{owner_login}/{repo_name}/contributors?per_page=3", gh_token)
            if c_err and any(code in c_err for code in ("HTTP 401", "HTTP 403", "HTTP 429")):
                last_error = c_err
                break
            if not isinstance(contribs, list):
                continue

            for item in contribs:
                login = (item.get("login") or "").strip()
                if not login or login in seen_users or item.get("type") != "User":
                    continue
                seen_users.add(login)

                profile, p_err = _gh_request(f"/users/{login}", gh_token)
                if p_err and any(code in p_err for code in ("HTTP 401", "HTTP 403", "HTTP 429")):
                    last_error = p_err
                    break
                if not isinstance(profile, dict):
                    continue

                email = (profile.get("email") or "").strip()
                if not email:
                    email = _find_commit_email(owner_login, repo_name, login, gh_token)

                twitter_user = (profile.get("twitter_username") or "").strip().lstrip("@")
                twitter_url = f"https://x.com{twitter_user}" if twitter_user else ""
                blog = (profile.get("blog") or "").strip()
                github_url = (profile.get("html_url") or f"https://github.com/{login}").strip()
                company_name = (profile.get("company") or owner_login).strip().lstrip("@")

                if not (email or twitter_url or blog):
                    continue

                _, is_new = upsert_lead({
                    "company": company_name,
                    "repo": repo_name,
                    "topic": topic,
                    "lead_name": (profile.get("name") or login).strip(),
                    "email": email,
                    "twitter": twitter_url,
                    "website": blog,
                    "github": github_url,
                })
                if is_new:
                    added_count += 1
                else:
                    updated_count += 1

        if any(code in last_error for code in ("HTTP 401", "HTTP 403", "HTTP 429")):
            break

    return {
        "added": added_count,
        "updated": updated_count,
        "scanned_repos": scanned_repos,
        "total_scanned_users": len(seen_users),
        "error": last_error,
    }
