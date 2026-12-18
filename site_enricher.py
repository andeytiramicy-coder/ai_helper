import re
import ssl
import urllib.request
from storage import get_conn, init_db

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
LINKEDIN_RE = re.compile(r"https?://(?:www\.)?linkedin\.com/(?:company|in)/[a-zA-Z0-9_-]+", re.I)
BAD_EXT = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js", ".woff")
SUBPAGES = ("", "/contact", "/contacts", "/about", "/team", "/careers")


def _fetch_html(url: str) -> str:
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LeadRadar/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=8, context=ctx) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" not in ctype and "text/plain" not in ctype:
                return ""
            return resp.read(250_000).decode("utf-8", errors="ignore")
    except Exception:
        return ""


def _normalize_url(raw: str) -> str:
    s = raw.strip()
    if not s:
        return ""
    if not s.startswith(("http://", "https://")):
        s = "https://" + s
    return s.rstrip("/")


def enrich_all_websites(limit: int = 30) -> dict[str, int]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, website, email, summary FROM leads WHERE website != '' AND email = '' ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()

    enriched = 0
    for r in rows:
        lead_id = int(r["id"])
        base_url = _normalize_url(r["website"])
        if not base_url or "github.com" in base_url or "twitter.com" in base_url or "x.com" in base_url:
            continue

        found_email = ""
        found_li = ""
        for sub in SUBPAGES:
            html = _fetch_html(base_url + sub)
            if not html:
                continue
            if not found_email:
                for m in EMAIL_RE.findall(html):
                    low = m.lower()
                    if not any(low.endswith(ext) for ext in BAD_EXT) and "example.com" not in low and "sentry" not in low:
                        found_email = low
                        break
            if not found_li:
                li_m = LINKEDIN_RE.search(html)
                if li_m:
                    found_li = li_m.group(0)
            if found_email and found_li:
                break

        if found_email or found_li:
            with get_conn() as conn:
                if found_email:
                    conn.execute("UPDATE leads SET email = ? WHERE id = ?", (found_email, lead_id))
                if found_li:
                    cur_sum = (r["summary"] or "").strip()
                    if found_li not in cur_sum:
                        new_sum = f"{cur_sum}\nLinkedIn: {found_li}".strip()
                        conn.execute("UPDATE leads SET summary = ? WHERE id = ?", (new_sum, lead_id))
            enriched += 1

    return {"checked": len(rows), "enriched": enriched}
