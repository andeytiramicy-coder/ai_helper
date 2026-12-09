import asyncio
import sys
from collections import defaultdict
from urllib.parse import urljoin, urlparse, urldefrag

import httpx
from bs4 import BeautifulSoup

SKIP_EXT = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".zip", ".rar",
    ".css", ".js", ".mp4", ".mp3", ".avi", ".xml", ".json"
)


async def crawl_site(start_url: str, max_pages: int = 200):
    parsed_start = urlparse(start_url)
    base_domain = parsed_start.netloc.lower()
    base_scheme = parsed_start.scheme or "https"

    visited = set()
    queue = asyncio.Queue()
    await queue.put((start_url, "Стартовый URL"))

    errors_4xx_5xx = []
    redirects = []
    pages_data = []

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    }
    semaphore = asyncio.Semaphore(10)

    async def fetch_worker(client: httpx.AsyncClient):
        while not queue.empty() and len(visited) < max_pages:
            try:
                url, referrer = queue.get_nowait()
            except asyncio.QueueEmpty:
                break

            if url in visited:
                queue.task_done()
                continue
            visited.add(url)

            print(f"[{len(visited)}/{max_pages}] Проверка: {url}")

            async with semaphore:
                try:
                    resp = await client.get(url, follow_redirects=True, timeout=15.0)
                except Exception as e:
                    errors_4xx_5xx.append((url, f"Ошибка соединения: {type(e).__name__}", referrer))
                    queue.task_done()
                    continue

            if resp.history:
                first_status = resp.history[0].status_code
                final_url = str(resp.url)
                if url.rstrip("/") != final_url.rstrip("/"):
                    redirects.append((referrer, url, first_status, final_url))

            status = resp.status_code
            if status >= 400:
                errors_4xx_5xx.append((url, status, referrer))
                queue.task_done()
                continue

            content_type = resp.headers.get("content-type", "").lower()
            if "text/html" not in content_type:
                queue.task_done()
                continue

            soup = BeautifulSoup(resp.text, "html.parser")

            title_tag = soup.find("title")
            title_text = title_tag.get_text(strip=True) if title_tag else ""

            desc_tag = soup.find("meta", attrs={"name": lambda x: x and x.lower() == "description"})
            desc_text = desc_tag.get("content", "").strip() if desc_tag else ""

            h1_tags = [h.get_text(" ", strip=True) for h in soup.find_all("h1")]

            pages_data.append({
                "url": str(resp.url),
                "title": title_text,
                "description": desc_text,
                "h1": h1_tags
            })

            for a in soup.find_all("a", href=True):
                raw_href = a["href"].strip()
                if not raw_href or raw_href.startswith(("mailto:", "tel:", "javascript:", "#")):
                    continue
                full_url = urljoin(str(resp.url), raw_href)
                clean_url, _ = urldefrag(full_url)
                p = urlparse(clean_url)

                if p.scheme not in ("http", "https"):
                    continue
                if p.netloc.lower() != base_domain:
                    continue
                if any(p.path.lower().endswith(ext) for ext in SKIP_EXT):
                    continue

                normalized = f"{base_scheme}://{base_domain}{p.path}"
                if p.query:
                    normalized += f"?{p.query}"

                if normalized not in visited and len(visited) + queue.qsize() < max_pages * 2:
                    await queue.put((normalized, str(resp.url)))

            queue.task_done()

    async with httpx.AsyncClient(headers=headers, verify=False) as client:
        workers = [asyncio.create_task(fetch_worker(client)) for _ in range(10)]
        await asyncio.gather(*workers)

    return pages_data, errors_4xx_5xx, redirects


def build_report(start_url: str, pages_data: list, errors: list, redirects: list, out_file: str = "audit_report.md"):
    title_map = defaultdict(list)
    desc_map = defaultdict(list)
    empty_titles = []
    empty_descs = []
    h1_issues = []

    for p in pages_data:
        u = p["url"]
        t = p["title"]
        d = p["description"]
        h1s = p["h1"]

        if not t:
            empty_titles.append(u)
        else:
            title_map[t].append(u)

        if not d:
            empty_descs.append(u)
        else:
            desc_map[d].append(u)

        if len(h1s) == 0:
            h1_issues.append((u, "Отсутствует H1", "-"))
        elif len(h1s) > 1:
            h1_issues.append((u, f"Несколько H1 ({len(h1s)} шт.)", " | ".join(h1s)))

    dup_titles = {k: v for k, v in title_map.items() if len(v) > 1}
    dup_descs = {k: v for k, v in desc_map.items() if len(v) > 1}

    lines = [
        f"# Технический SEO-аудит сайта {start_url}\n",
        f"**Просканировано уникальных URL:** {len(pages_data) + len(errors)}\n",
        "## 1. Три наиболее важные проблемы и план их исправления\n",
        f"1. **Битые страницы (ошибки 4xx/5xx — найдено {len(errors)} шт.):** Наличие внутренних ссылок на несуществующие страницы ухудшает краулинговый бюджет и поведенческие факторы. *План:* удалить ссылки на 404-страницы из меню/контента либо настроить 301-редирект на релевантные разделы.",
        f"2. **Проблемы с тегами Title и Description (пустых Title: {len(empty_titles)}, дублей Title: {len(dup_titles)}; пустых Description: {len(empty_descs)}, дублей Description: {len(dup_descs)}):** Дублирующиеся или пустые мета-теги снижают CTR в выдаче и вызывают каннибализацию запросов. *План:* внедрить шаблоны автогенерации уникальных Title/Description для типовых страниц (врачи, услуги, статьи) и прописать вручную для основных разделов.",
        f"3. **Ошибки структуры заголовков H1 ({len(h1_issues)} стр.) и внутренние редиректы ({len(redirects)} шт.):** Отсутствие H1 или наличие нескольких H1 размывает релевантность документа, а ссылки на 301/302 создают лишнюю нагрузку при обходе. *План:* оставить ровно один уникальный H1 на каждой странице и заменить внутренние ссылки на конечные URL без редиректов.\n",
        "## 2. Страницы с ошибками 4xx / 5xx\n",
        "| URL с ошибкой | Код ответа | Откуда ведёт ссылка |",
        "| :--- | :--- | :--- |"
    ]

    if errors:
        for u, code, ref in errors:
            lines.append(f"| {u} | {code} | {ref} |")
    else:
        lines.append("| Ошибок 4xx/5xx в пределах обхода не найдено | - | - |")

    lines.extend([
        "\n## 3. Внутренние ссылки, ведущие на редиректы (301 / 302)\n",
        "| Исходная страница | Ссылка в коде (редирект) | Код | Конечный URL |",
        "| :--- | :--- | :--- | :--- |"
    ])

    if redirects:
        for ref, old_u, code, new_u in redirects[:100]:
            lines.append(f"| {ref} | {old_u} | {code} | {new_u} |")
    else:
        lines.append("| Внутренних ссылок на редиректы не найдено | - | - | - |")

    lines.extend([
        "\n## 4. Отсутствие и дубли Title / Description\n",
        "| Проблема | Значение тега | Страницы (URL) |",
        "| :--- | :--- | :--- |"
    ])

    for u in empty_titles:
        lines.append(f"| Отсутствует Title | - | {u} |")
    for t, urls in dup_titles.items():
        lines.append(f"| Дубль Title ({len(urls)} стр.) | {t} | {', '.join(urls[:5])} |")
    for u in empty_descs:
        lines.append(f"| Отсутствует Description | - | {u} |")
    for d, urls in dup_descs.items():
        lines.append(f"| Дубль Description ({len(urls)} стр.) | {d[:80]}... | {', '.join(urls[:5])} |")

    if not (empty_titles or dup_titles or empty_descs or dup_descs):
        lines.append("| Проблем с Title и Description не найдено | - | - |")

    lines.extend([
        "\n## 5. Проблемы с заголовками H1\n",
        "| Страница (URL) | Проблема | Найденные H1 |",
        "| :--- | :--- | :--- |"
    ])

    if h1_issues:
        for u, prob, val in h1_issues[:100]:
            lines.append(f"| {u} | {prob} | {val} |")
    else:
        lines.append("| На всех проверенных страницах ровно один H1 | - | - |")

    with open(out_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\nГотово! Отчёт сохранён в {out_file}")


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "https://inuclear.ru/"
    pages, errs, redirs = asyncio.run(crawl_site(target, max_pages=200))
    build_report(target, pages, errs, redirs)
