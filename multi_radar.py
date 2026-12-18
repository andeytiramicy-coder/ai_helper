import html
import json
import re
import ssl
import subprocess
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any
from storage import init_db, upsert_lead

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
URL_RE = re.compile(r"https?://[^\s\"'<>]+")
TAG_RE = re.compile(r"<[^>]+>")
TARGET_KWS = (
    "python", "fastapi", "ai", "llm", "agent", "backend",
    "automation", "scraper", "saas", "software", "engineer", "developer",
)

HN_API = "/".join(["https:", "", "https://algolia.com", "api", "v1"])
HN_ITEM = "/".join(["https:", "", "https://ycombinator.com", "item?id="])
HN_REF = "/".join(["https:", "", "https://ycombinator.com", ""])
REM_RSS = "/".join(["https:", "", "remotive.com", "remote-jobs", "feed"])
REM_REF = "/".join(["https:", "", "remotive.com", ""])
ARB_API = "/".join(["https:", "", "www.arbeitnow.com", "api", "job-board-api"])
ARB_REF = "/".join(["https:", "", "www.arbeitnow.com", ""])
TR_URL = "/".join(["https:", "", "https://googleapis.com", "translate_a", "single?client=gtx&sl=en&tl=ru&dt=t&q="])
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

def translate_ru(text: str) -> str:
    clean = re.sub(r"\s+", " ", (text or "")).strip()[:450]
    if not clean:
        return ""
    try:
        req = urllib.request.Request(TR_URL + urllib.parse.quote(clean), headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return "".join(part[0] for part in data[0] if part and part[0])
    except Exception:
        return clean

def _fetch_text(url: str, referer: str = "") -> str:
    headers = {"User-Agent": UA, "Accept": "application/json, application/xml, text/xml, */*"}
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    ctx = ssl._create_unverified_context()
    try:
        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except Exception:
        cmd = ["curl.exe", "-sS", "-L", "--compressed", "--max-time", "15", "-H", f"User-Agent: {UA}", url]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return res.stdout if res.returncode == 0 else ""
        except Exception:
            return ""

def _get_json(url: str, referer: str = "") -> dict[str, Any] | None:
    raw = _fetch_text(url, referer).strip()
    if raw.startswith("{"):
        try:
            return json.loads(raw)
        except Exception:
            pass
    return None

def _clean_html(raw: str) -> str:
    txt = html.unescape(raw or "").replace("<p>", "\n").replace("<br>", "\n")
    return re.sub(r"\s+", " ", TAG_RE.sub(" ", txt)).strip()

def _extract_email(text: str, ignore: tuple[str, ...] = ()) -> str:
    for m in EMAIL_RE.findall(text or ""):
        low = m.lower()
        if not any(dom in low for dom in ignore):
            return low
    return ""

def scan_hn_hiring(max_items: int = 120) -> dict[str, int]:
    init_db()
    q = urllib.parse.quote("Ask HN: Who is hiring?")
    stories = _get_json(f"{HN_API}/search_by_date?query={q}&tags=story&hitsPerPage=3", referer=HN_REF)
    if not isinstance(stories, dict) or not stories.get("hits"):
        return {"added": 0, "updated": 0}
    story_id = stories["hits"][0]["objectID"]
    comments = _get_json(f"{HN_API}/search?tags=comment,story_{story_id}&hitsPerPage={max_items}", referer=HN_REF)
    if not isinstance(comments, dict):
        return {"added": 0, "updated": 0}
    added, updated = 0, 0
    for hit in comments.get("hits", []):
        raw_txt = html.unescape(hit.get("comment_text") or "").replace("<p>", "\n").replace("<br>", "\n")
        text = TAG_RE.sub(" ", raw_txt)
        low = text.lower()
        if "us only" in low or "onsite only" in low or not any(k in low for k in TARGET_KWS):
            continue
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]
        first = lines[0] if lines else ""
        parts = [p.strip() for p in first.split("|") if p.strip()]
        company = parts[0][:50] if parts else (hit.get("author") or "Startup")
        role_hint = parts[1][:55] if len(parts) > 1 else "Remote Python / AI Startup"
        email = _extract_email(text, ignore=("ycombinator", "example.com"))
        urls = [u.rstrip(").,;") for u in URL_RE.findall(text) if "ycombinator" not in u.lower()]
        website = urls[0] if urls else ""
        if not (email or website):
            continue
        body_en = " ".join(lines[1:4])[:450] or first[:450]
        _, is_new = upsert_lead({
            "company": company, "repo": role_hint, "topic": "YC / HN Стартапы",
            "lead_name": (hit.get("author") or "Founder / CTO").strip(),
            "email": email, "website": website, "github": f"{HN_ITEM}{hit.get('objectID')}",
            "summary": f"RU: {translate_ru(body_en)}\n\nEN: {body_en}",
        })
        added += int(is_new)
        updated += int(not is_new)
    return {"added": added, "updated": updated}

def scan_remotive_companies() -> dict[str, int]:
    init_db()
    xml_raw = _fetch_text(REM_RSS, referer=REM_REF)
    if not xml_raw or "<item>" not in xml_raw:
        return {"added": 0, "updated": 0}
    try:
        root = ET.fromstring(xml_raw)
    except Exception:
        return {"added": 0, "updated": 0}
    added, updated = 0, 0
    for item in root.findall(".//item")[:80]:
        raw_title = (item.findtext("title") or "").strip()
        job_url = (item.findtext("link") or "").strip()
        clean_desc = _clean_html(item.findtext("description") or "")
        if not any(k in f"{raw_title} {clean_desc[:200]}".lower() for k in TARGET_KWS):
            continue
        if " at " in raw_title:
            role, company = raw_title.rsplit(" at ", 1)
        elif " - " in raw_title:
            company, role = raw_title.split(" - ", 1)
        else:
            company, role = "Remotive Startup", raw_title
        company = company.strip()[:50]
        email = _extract_email(clean_desc, ignore=("remotive.com", "remotive.io", "example.com"))
        desc_en = clean_desc[:450]
        _, is_new = upsert_lead({
            "company": company, "repo": f"{role.strip()[:55]} (Remote)", "topic": "Удалённые SaaS",
            "lead_name": f"{company} Hiring", "email": email, "website": job_url, "github": job_url,
            "summary": f"RU: {translate_ru(desc_en)}\n\nEN: {desc_en}",
        })
        added += int(is_new)
        updated += int(not is_new)
    return {"added": added, "updated": updated}

def scan_arbeitnow_companies() -> dict[str, int]:
    init_db()
    data = _get_json(ARB_API, referer=ARB_REF)
    if not isinstance(data, dict):
        return {"added": 0, "updated": 0}
    added, updated = 0, 0
    for job in data.get("data", []):
        title = (job.get("title") or "").strip()
        tags = " ".join(job.get("tags") or [])
        if not any(k in f"{title} {tags}".lower() for k in TARGET_KWS):
            continue
        company = (job.get("company_name") or "").strip()
        job_url = (job.get("url") or "").strip()
        if not company:
            continue
        clean_desc = _clean_html(job.get("description") or "")
        email = _extract_email(clean_desc, ignore=("arbeitnow.com", "example.com"))
        desc_en = clean_desc[:450]
        _, is_new = upsert_lead({
            "company": company, "repo": f"{title[:55]} (EU)", "topic": "EU Стартапы",
            "lead_name": f"{company} HR", "email": email, "website": job_url, "github": job_url,
            "summary": f"RU: {translate_ru(desc_en)}\n\nEN: {desc_en}",
        })
        added += int(is_new)
        updated += int(not is_new)
    return {"added": added, "updated": updated}
