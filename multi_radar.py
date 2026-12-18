import html
import json
import re
import ssl
import urllib.parse
import urllib.request
from typing import Any
from storage import init_db, upsert_lead

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
URL_RE = re.compile(r"https?://[^\s\"'<>]+")
TAG_RE = re.compile(r"<[^>]+>")
TARGET_KWS = (
    "python",
    "fastapi",
    "ai",
    "llm",
    "agent",
    "backend",
    "automation",
    "scraper",
    "saas",
    "software",
    "engineer",
    "developer",
)

HN_API = "https://algolia.com"
HN_ITEM = "https://ycombinator.com"
REM_URL = "https://remotive.com"
TR_URL = "https://googleapis.com"


def translate_ru(text: str) -> str:
    clean = re.sub(r"\s+", " ", (text or "")).strip()[:500]
    if not clean:
        return ""
    try:
        req = urllib.request.Request(
            TR_URL + urllib.parse.quote(clean),
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0 Safari/537.36"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return "".join(part[0] for part in data[0] if part and part[0])
    except Exception:
        return clean


def _get_json(url: str, referer: str = "") -> dict[str, Any] | None:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if referer:
        headers["Referer"] = referer
        headers["Origin"] = referer.rstrip("/")
    req = urllib.request.Request(url, headers=headers)
    ctx = ssl._create_unverified_context()
    try:
        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(f"[WARN] {url}: {exc}", flush=True)
        return None


def _clean_html(raw: str) -> str:
    txt = html.unescape(raw or "").replace("<p>", "\n").replace("<br>", "\n")
    return TAG_RE.sub(" ", txt)


def _extract_email(text: str, ignore_domains: tuple[str, ...] = ()) -> str:
    for m in EMAIL_RE.findall(text or ""):
        low = m.lower()
        if any(dom in low for dom in ignore_domains):
            continue
        return low
    return ""


def scan_hn_hiring(max_items: int = 120) -> dict[str, int]:
    init_db()
    q = urllib.parse.quote("Ask HN: Who is hiring?")
    stories = _get_json(f"{HN_API}/search_by_date?query={q}&tags=story&hitsPerPage=3", referer="https://ycombinator.com")
    if not isinstance(stories, dict) or not stories.get("hits"):
        return {"added": 0, "updated": 0}
    story_id = stories["hits"][0]["objectID"]
    comments = _get_json(
        f"{HN_API}/search?tags=comment,story_{story_id}&hitsPerPage={max_items}",
        referer="https://ycombinator.com",
    )
    if not isinstance(comments, dict):
        return {"added": 0, "updated": 0}
    added, updated = 0, 0
    for hit in comments.get("hits", []):
        text = _clean_html(hit.get("comment_text") or "")
        low = text.lower()
        if "us only" in low or "onsite only" in low:
            continue
        if not any(k in low for k in TARGET_KWS):
            continue
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]
        first = lines[0] if lines else ""
        parts = [p.strip() for p in first.split("|") if p.strip()]
        company = parts[0][:50] if parts else (hit.get("author") or "Startup")
        role_hint = parts[1][:55] if len(parts) > 1 else "Remote Python / AI Startup"
        email = _extract_email(text, ignore_domains=("ycombinator", "example.com"))
        urls = [u.rstrip(").,;") for u in URL_RE.findall(text) if "ycombinator" not in u.lower()]
        website = urls[0] if urls else ""
        if not (email or website):
            continue
        body_en = " ".join(lines[1:4])[:480] or first[:480]
        ru_sum = translate_ru(body_en)
        _, is_new = upsert_lead({
            "company": company,
            "repo": role_hint,
            "topic": "YC / HN Стартапы",
            "lead_name": (hit.get("author") or "Founder / CTO").strip(),
            "email": email,
            "website": website,
            "github": f"{HN_ITEM}{hit.get('objectID')}",
            "summary": f"RU: {ru_sum}\n\nEN: {body_en}",
        })
        added += int(is_new)
        updated += int(not is_new)
    return {"added": added, "updated": updated}


def scan_remotive_companies() -> dict[str, int]:
    init_db()
    data = _get_json(REM_URL, referer="https://remotive.com")
    if not isinstance(data, dict):
        return {"added": 0, "updated": 0}
    added, updated = 0, 0
    for job in data.get("jobs", []):
        title = (job.get("title") or "").strip()
        tags = " ".join(job.get("tags") or [])
        loc = (job.get("candidate_required_location") or "").lower()
        if "usa only" in loc or "us only" in loc:
            continue
        if not any(k in f"{title} {tags}".lower() for k in TARGET_KWS):
            continue
        company = (job.get("company_name") or "").strip()
        job_url = (job.get("url") or "").strip()
        raw_desc = job.get("description") or ""
        clean_desc = _clean_html(raw_desc)
        email = _extract_email(clean_desc, ignore_domains=("remotive.com", "remotive.io", "example.com"))
        desc_en = re.sub(r"\s+", " ", clean_desc).strip()[:480]
        if not company:
            continue
        ru_sum = translate_ru(desc_en)
        _, is_new = upsert_lead({
            "company": company,
            "repo": f"{title[:55]} (Remote)",
            "topic": "Удалённые SaaS",
            "lead_name": f"{company} Hiring",
            "email": email,
            "website": job_url,
            "github": job_url,
            "summary": f"RU: {ru_sum}\n\nEN: {desc_en}",
        })
        added += int(is_new)
        updated += int(not is_new)
    return {"added": added, "updated": updated}


def scan_arbeitnow_companies() -> dict[str, int]:
    return {"added": 0, "updated": 0}
