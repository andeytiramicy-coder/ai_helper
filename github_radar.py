from datetime import datetime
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
GH_API_BASE = "https://" + "api" + ".github" + ".com"
TOKEN_KEYS = ("GITHUB_TOKEN", "GH_TOKEN")
LOG_FILE = Path(r"C:\Projects\lead_radar\logs\scan_debug.log")

def log_debug(msg: str) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

def _mask_token(tok: str) -> str:
    if not tok:
        return "NONE"
    return f"{tok[:4]}...{tok[-3:]} (len={len(tok)})" if len(tok) > 8 else f"len={len(tok)}"

def _load_env_token_with_src() -> tuple[str, str]:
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
                        return val, f"{env_f}:{key}"
    return "", "not_found"

def get_github_token_info(explicit_token: str | None = None) -> tuple[str, str]:
    if explicit_token is not None and explicit_token.strip():
        return explicit_token.strip(), "explicit_arg"
    for key in TOKEN_KEYS:
        val = (os.getenv(key) or "").strip()
        if val:
            return val, f"os.environ:{key}"
    return _load_env_token_with_src()

def get_github_token(explicit_token: str | None = None) -> str:
    tok, _ = get_github_token_info(explicit_token)
    return tok

def _gh_request(endpoint: str, token: str = "") -> tuple[dict[str, Any] | list[Any] | None, str]:
    url = f"{GH_API_BASE}{endpoint}"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "LeadRadar-Scanner/2.6",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            rem = resp.headers.get("X-RateLimit-Remaining", "?")
            lim = resp.headers.get("X-RateLimit-Limit", "?")
            log_debug(f"GET {url} -> 200 OK | rate={rem}/{lim}")
            return json.loads(resp.read().decode("utf-8")), ""
    except urllib.error.HTTPError as exc:
        rem = exc.headers.get("X-RateLimit-Remaining", "?")
        lim = exc.headers.get("X-RateLimit-Limit", "?")
        err_msg = f"HTTP {exc.code} ({exc.reason}), remaining={rem}/{lim}, token={_mask_token(token)}"
        log_debug(f"GET {url} -> FAIL | {err_msg}")
        if token and exc.code in (401, 403, 404):
            log_debug(f"Retry without token: {url}")
            return _gh_request(endpoint, "")
        return None, err_msg
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}"
        log_debug(f"GET {url} -> EXC | {err_msg}")
        return None, err_msg

def get_rate_limit(token: str | None = None) -> dict[str, Any]:
    gh_token, src = get_github_token_info(token)
    log_debug(f"Check rate_limit | source={src} | token={_mask_token(gh_token)}")
    data, err = _gh_request("/rate_limit", gh_token)
    if not isinstance(data, dict):
        return {"ok": False, "has_token": bool(gh_token), "limit": 0, "remaining": 0, "error": err}
    resources = data.get("resources") or {}
    core = resources.get("core") or data.get("rate") or {}
    search = resources.get("search") or {}
    return {
        "ok": True,
        "has_token": bool(gh_token),
        "token_source": src,
        "limit": int(core.get("limit", 0)),
        "remaining": int(core.get("remaining", 0)),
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
    gh_token, tok_src = get_github_token_info(token)
    log_debug(
        f"=== START GITHUB SCAN === topics={active_topics} pushed_after={pushed_after} "
        f"token_src={tok_src} token={_mask_token(gh_token)}"
    )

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
            log_debug(f"Topic '{topic}' search error: {err}")
            if any(code in err for code in ("HTTP 401", "HTTP 403", "HTTP 429")):
                break
            continue
        if not isinstance(search_res, dict):
            log_debug(f"Topic '{topic}' invalid search response")
            continue

        items = search_res.get("items") or []
        scanned_repos += len(items)
        log_debug(f"Topic '{topic}': total_count={search_res.get('total_count', '?')}, fetched_items={len(items)}")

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
                log_debug(f"Repo {owner_login}/{repo_name}: no contributors list")
                continue

            for item in contribs:
                login = (item.get("login") or "").strip()
                if not login:
                    continue
                if login in seen_users:
                    log_debug(f"Skip user {login}: already seen in this run")
                    continue
                if item.get("type") != "User":
                    log_debug(f"Skip {login}: type={item.get('type')}")
                    continue
                seen_users.add(login)

                profile, p_err = _gh_request(f"/users/{login}", gh_token)
                if p_err and any(code in p_err for code in ("HTTP 401", "HTTP 403", "HTTP 429")):
                    last_error = p_err
                    break
                if not isinstance(profile, dict):
                    log_debug(f"Skip user {login}: failed to load profile")
                    continue

                email = (profile.get("email") or "").strip()
                if not email:
                    email = _find_commit_email(owner_login, repo_name, login, gh_token)

                twitter_user = (profile.get("twitter_username") or "").strip().lstrip("@")
                twitter_url = f"https://x.com{twitter_user}" if twitter_user else ""
                blog = (profile.get("blog") or "").strip()
                github_url = (profile.get("html_url") or f"https://github.com{login}").strip()
                company_name = (profile.get("company") or owner_login).strip().lstrip("@")

                if not (email or twitter_url or blog):
                    log_debug(f"Filter out {login} ({owner_login}/{repo_name}): no email, no twitter, no blog")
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
                    log_debug(f"ADDED lead: {login} | email={email or '-'} | site={blog or '-'} | x={twitter_url or '-'}")
                else:
                    updated_count += 1
                    log_debug(f"UPDATED lead: {login}")

        if any(code in last_error for code in ("HTTP 401", "HTTP 403", "HTTP 429")):
            break

    log_debug(
        f"=== END GITHUB SCAN === added={added_count} updated={updated_count} "
        f"repos={scanned_repos} users={len(seen_users)} error={last_error or 'none'}"
    )
    return {
        "added": added_count,
        "updated": updated_count,
        "scanned_repos": scanned_repos,
        "total_scanned_users": len(seen_users),
        "error": last_error,
    }
