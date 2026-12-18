from pathlib import Path
import json
import os
import time
import urllib.parse
import urllib.request
from typing import Any

from storage import init_db, upsert_lead

def _load_env_token() -> str:
    env_f = Path(__file__).resolve().parent / ".env"
    if env_f.exists():
        for ln in env_f.read_text("utf-8", errors="ignore").splitlines():
            if ln.strip().startswith("GITHUB_TOKEN="):
                return ln.split("=", 1)[1].strip().strip('"').strip("'")
    return ""

DEFAULT_TOPICS = [
    "fastapi", "llm-agent", "ai-automation", "python-backend",
    "langchain", "rag", "openai", "crewai", "playwright", "scrapy", "aiogram", "django",
]
GH_API_BASE = "/".join(["https:", "", "https://github.com"])
GH_WEB_BASE = "/".join(["https:", "", "github.com"])
X_WEB_BASE = "/".join(["https:", "", "x.com"])

def _gh_request(endpoint: str, token: str = "") -> dict[str, Any] | list[Any] | None:
    url = f"{GH_API_BASE}{endpoint}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "LeadRadar-Scanner/2.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(f"[WARN] GitHub API {url}: {exc}", flush=True)
        return None

def _find_commit_email(owner: str, repo: str, login: str, token: str) -> str:
    commits = _gh_request(f"/repos/{owner}/{repo}/commits?author={login}&per_page=3", token)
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
    per_topic: int = 25,
    token: str | None = None,
) -> dict[str, int]:
    init_db()
    active_topics = topics or DEFAULT_TOPICS
    gh_token = (token if token is not None else (os.getenv("GITHUB_TOKEN", "") or _load_env_token())).strip()

    seen_users: set[str] = set()
    added_count = 0
    updated_count = 0

    for topic in active_topics:
        q = urllib.parse.quote(f"{topic} language:Python stars:25..20000 pushed:>{pushed_after}")
        search_res = _gh_request(f"/search/repositories?q={q}&sort=updated&per_page={per_topic}", gh_token)
        if not isinstance(search_res, dict):
            continue

        for repo in search_res.get("items", []):
            owner = repo.get("owner") or {}
            owner_login = (owner.get("login") or "").strip()
            repo_name = (repo.get("name") or "").strip()
            if not owner_login or not repo_name:
                continue

            contribs = _gh_request(f"/repos/{owner_login}/{repo_name}/contributors?per_page=4", gh_token)
            if not isinstance(contribs, list):
                continue

            for item in contribs:
                login = (item.get("login") or "").strip()
                if not login or login in seen_users or item.get("type") != "User":
                    continue
                seen_users.add(login)

                profile = _gh_request(f"/users/{login}", gh_token)
                if not isinstance(profile, dict):
                    continue

                email = (profile.get("email") or "").strip()
                if not email:
                    email = _find_commit_email(owner_login, repo_name, login, gh_token)

                twitter_user = (profile.get("twitter_username") or "").strip()
                twitter_url = f"{X_WEB_BASE}/{twitter_user}" if twitter_user else ""
                blog = (profile.get("blog") or "").strip()
                github_url = (profile.get("html_url") or f"{GH_WEB_BASE}/{login}").strip()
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
                time.sleep(0.15)
        time.sleep(0.5)

    return {"added": added_count, "updated": updated_count, "total_scanned_users": len(seen_users)}
