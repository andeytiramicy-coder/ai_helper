import os
import re
import json
import html
import logging
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

KEYWORDS = ["rust", "python", "ai", "llm", "agent", "godot"]
KEYWORD_PATTERN = re.compile(r"\b(" + "|".join(re.escape(k) for k in KEYWORDS) + r")\b", re.IGNORECASE)
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; LeadRadar/1.0)"}


def clean_text(text: str) -> str:
    if not text:
        return ""
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="replace")
    try:
        text = text.encode("latin1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.encode("utf-8", errors="ignore").decode("utf-8")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def matches_keywords(*texts: str) -> list[str]:
    combined = " ".join(t for t in texts if t)
    return sorted({m.group(0).lower() for m in KEYWORD_PATTERN.finditer(combined)})


def fetch_url(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        charset = resp.headers.get_content_charset() or "utf-8"
        try:
            return raw.decode(charset, errors="replace")
        except LookupError:
            return raw.decode("utf-8", errors="replace")


def fetch_hn_who_is_hiring() -> list[dict]:
    results = []
    try:
        search_url = "https://algolia.com"
        data = json.loads(fetch_url(search_url))
        hits = data.get("hits", [])
        if not hits:
            return results
        story_id = hits[0].get("objectID")
        if not story_id:
            return results

        story_data = json.loads(fetch_url(f"https://algolia.com{story_id}"))
        for comment in story_data.get("children", []):
            cleaned = clean_text(comment.get("text") or "")
            matched = matches_keywords(cleaned)
            if not cleaned or not matched:
                continue
            first_line = cleaned.split("|")[0][:120].strip()
            cid = comment.get("id")
            results.append({
                "source": "Hacker News Who is hiring",
                "topic": clean_text(f"[HN Hiring] {first_line}"),
                "summary": clean_text(cleaned[:600]),
                "url": f"https://ycombinator.com{cid}" if cid else f"https://ycombinator.com{story_id}",
                "tags": matched,
                "created_at": comment.get("created_at") or datetime.now(timezone.utc).isoformat(),
            })
    except Exception as e:
        logging.error(f"HN Who is hiring error: {e}")
    return results


def fetch_work_with_indies() -> list[dict]:
    results = []
    fetched_xml = None
    for rss_url in ("https://workwithindies.com", "https://workwithindies.com"):
        try:
            content = fetch_url(rss_url)
            if "<rss" in content or "<feed" in content:
                fetched_xml = content
                break
        except Exception:
            continue

    if fetched_xml:
        try:
            root = ET.fromstring(fetched_xml)
            ns = "{http://w3.org}"
            items = root.findall(".//item") or root.findall(f".//{ns}entry")
            for item in items:
                title_el = item.find("title") if item.find("title") is not None else item.find(f"{ns}title")
                desc_el = item.find("description") if item.find("description") is not None else item.find(f"{ns}summary")
                link_el = item.find("link") if item.find("link") is not None else item.find(f"{ns}link")
                pub_el = item.find("pubDate") if item.find("pubDate") is not None else item.find(f"{ns}updated")

                title = clean_text(title_el.text if title_el is not None and title_el.text else "")
                desc = clean_text(desc_el.text if desc_el is not None and desc_el.text else "")
                link = link_el.attrib.get("href") or (link_el.text or "").strip() if link_el is not None else ""
                matched = matches_keywords(title, desc)
                if not matched:
                    continue
                results.append({
                    "source": "Work With Indies",
                    "topic": clean_text(f"[Work With Indies] {title}"),
                    "summary": clean_text(desc[:600] or title),
                    "url": link or "https://workwithindies.com",
                    "tags": matched,
                    "created_at": clean_text(pub_el.text) if pub_el is not None and pub_el.text else datetime.now(timezone.utc).isoformat(),
                })
            return results
        except Exception as e:
            logging.warning(f"Work With Indies RSS parse failed, fallback to HTML: {e}")
