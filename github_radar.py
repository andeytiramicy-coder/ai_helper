import os
import re
import json
import time
import logging
import urllib.request
import urllib.parse
from datetime import datetime, timezone

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

EXCLUDE_RE = re.compile(
    r"\b(phd|ph\.d|research|researcher|lab|laboratory|university|professor|postdoc|academic|student|institute)\b",
    re.IGNORECASE,
)
QUERIES = [
    "topic:ai stars:5..400",
    "topic:llm stars:5..400",
    "topic:agent stars:5..400",
    "language:rust stars:5..400",
    "language:python stars:5..400",
    "topic:godot stars:5..400",
]


def gh_request(url: str) -> dict | list:
    headers = {
        "User-Agent": "LeadRadar/1.0",
        "Accept": "application/vnd.github+json",
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def normalize_url(raw: str, prefix: str) -> str:
    val = (raw or "").strip()
    if not val:
        return ""
    if val.startswith(("http://", "https://")):
        return val
    return f"{prefix.rstrip('/')}/{val.lstrip('/')}"


def is_commercial_or_social(user: dict) -> tuple[bool, str]:
    blog = (user.get("blog") or "").strip()
    twitter = (user.get("twitter_username") or "").strip()

    if twitter:
        return True, f"https://x.com{twitter.lstrip('@')}"

    if blog:
        url = blog if blog.startswith(("http://", "https://")) else f"https://{blog}"
        lower = url.lower()
        non_commercial = ("github.io", "gitlab.io", "edu", "ac.uk", "arxiv.org", "scholar.google", "orcid.org")
        if not any(bad in lower for bad in non_commercial):
            return True, url
    return False, ""


def has_enough_commits(owner: str, repo: str, default_branch: str) -> bool:
    try:
        url = f"https://github.com{owner}/{repo}/commits?sha={urllib.parse.quote(default_branch)}&per_page=15"
        commits = gh_request(url)
        return isinstance(commits, list) and len(commits) > 10
    except Exception:
        return False


def scan_github() -> list[dict]:
    leads = []
    seen_owners = set()

    for q in QUERIES:
        encoded_q = urllib.parse.quote(q)
        search_url = f"https://github.com{encoded_q}&sort=updated&order=desc&per_page=25"
        try:
            data = gh_request(search_url)
        except Exception as e:
            logging.error(f"Search failed for '{q}': {e}")
            continue

        for item in data.get("items", []):
            stars = item.get("stargazers_count", 0)
            if not (5 <= stars <= 400):
                continue

            owner_info = item.get("owner") or {}
            login = owner_info.get("login", "")
            repo_name = item.get("name", "")
            if not login or login in seen_owners:
                continue
            seen_owners.add(login)

            try:
                user = gh_request(f"https://github.com{login}")
            except Exception:
                continue

            bio_company = f"{user.get('bio') or ''} {user.get('company') or ''}"
            if EXCLUDE_RE.search(bio_company):
                continue

            ok_contact, contact_url = is_commercial_or_social(user)
            if not ok_contact:
                continue

            default_branch = item.get("default_branch") or "main"
            if not has_enough_commits(login, repo_name, default_branch):
                continue

            repo_url = f"https://github.com/{login}/{repo_name}"
            profile_url = f"https://github.com/{login}"
            desc = (item.get("description") or "").strip()
            leads.append({
                "source": "GitHub",
                "topic": f"[GitHub] {login}/{repo_name} ({stars}★)",
                "summary": f"{desc} | Bio: {(user.get('bio') or '').strip()} | Contact: {contact_url} | Profile: {profile_url}",
                "url": repo_url,
                "contact_url": contact_url,
                "profile_url": profile_url,
                "stars": stars,
                "created_at": item.get("pushed_at") or datetime.now(timezone.utc).isoformat(),
            })
            time.sleep(0.2)

    return leads


def main():
    results = scan_github()
    out_file = os.getenv("GITHUB_LEADS_OUTPUT", "github_leads.json")
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    logging.info(f"Saved {len(results)} filtered GitHub leads to {out_file}")


if __name__ == "__main__":
    main()
