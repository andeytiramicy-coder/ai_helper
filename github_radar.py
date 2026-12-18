import json
import os
import time
import urllib.parse
import urllib.request
from typing import Any

from storage import init_db, upsert_lead

DEFAULT_TOPICS = ["fastapi", "llm-agent", "ai-automation", "python-backend"]


def _gh_request(endpoint: str, token: str = "") -> dict[str, Any] | list[Any] | None:
    url = f"https://github.com{endpoint}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "LeadRadar-Scanner/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(f"[WARN] GitHub API {endpoint}: {exc}")
        return None


def scan_github_leads(
    topics: list[str] | None = None,
    pushed_after: str = "2026-06-01",
    per_topic: int = 12,
    token: str | None = None,
) -> dict[str, int]:
    init_db()
    active_topics = topics or DEFAULT_TOPICS
    gh_token = (token if token is not None else os.getenv("GITHUB_TOKEN", "")).strip()

    seen_orgs: set[str] = set()
    seen_users: set[str] = set()
    added_count = 0
    updated_count = 0

    for topic in active_topics:
        q = urllib.parse.quote(f"topic:{topic} stars:20..10000 pushed:>{pushed_after}")
        search_res = _gh_request(f"/search/repositories?q={q}&sort=updated&per_page={per_topic}", gh_token)
        if not isinstance(search_res, dict):
            continue

        for repo in search_res.get("items", []):
            owner = repo.get("owner") or {}
            if owner.get("type") != "Organization":
                continue

            org_login = (owner.get("login") or "").strip()
            if not org_login or org_login in seen_orgs:
                continue
            seen_orgs.add(org_login)

            org_data = _gh_request(f"/orgs/{org_login}", gh_token)
            org_dict = org_data if isinstance(org_data, dict) else {}
            company_name = (org_dict.get("name") or org_login).strip()
            company_site = (org_dict.get("blog") or "").strip()
            repo_name = (repo.get("name") or "").strip()

            contribs = _gh_request(f"/repos/{org_login}/{repo_name}/contributors?per_page=3", gh_token)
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
                twitter_user = (profile.get("twitter_username") or "").strip()
                twitter_url = f"https://x.com{twitter_user}" if twitter_user else ""
                blog = (profile.get("blog") or "").strip()
                github_url = (profile.get("html_url") or f"https://github.com{login}").strip()

                if not (email or twitter_url or blog):
                    continue

                _, is_new = upsert_lead({
                    "company": company_name,
                    "repo": repo_name,
                    "topic": topic,
                    "lead_name": (profile.get("name") or login).strip(),
                    "email": email,
                    "twitter": twitter_url,
                    "website": blog or company_site,
                    "github": github_url,
                })
                if is_new:
                    added_count += 1
                else:
                    updated_count += 1
                time.sleep(0.25)
        time.sleep(1.0)

    return {"added": added_count, "updated": updated_count, "total_scanned_users": len(seen_users)}


if __name__ == "__main__":
    stats = scan_github_leads()
    print(f"Scan finished: {stats}")
