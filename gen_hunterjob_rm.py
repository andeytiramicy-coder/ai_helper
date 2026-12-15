from pathlib import Path

F = chr(96) * 3
B = "https://shields.io"
U = "https://github.com"

def _tree(root: Path, prefix: str = "") -> list[str]:
    skip = {".git", ".venv", "venv", "__pycache__", ".backups", "logs", "reports"}
    items = sorted([p for p in root.iterdir() if p.name not in skip and not p.name.startswith(".") and p.suffix not in {".db", ".sqlite", ".bak"}], key=lambda p: (p.is_file(), p.name.lower()))
    lines = []
    for i, item in enumerate(items):
        last = i == len(items) - 1
        lines.append(f"{prefix}{'└── ' if last else '├── '}{item.name}{'/' if item.is_dir() else ''}")
        if item.is_dir():
            lines.extend(_tree(item, prefix + ("    " if last else "│   ")))
    return lines

proj = Path(r"C:\Projects\Hunterjob")
tree_txt = "\n".join([f"{proj.name}/"] + (_tree(proj) if proj.exists() else ["├── app.py", "├── database.py", "└── parsers/"]))

readme = (
    "# 🎯 Hunterjob — Automated Job & Freelance Aggregator\n\n"
    f"![Python]({B}Python-3.11+-3776AB?logo=python&logoColor=white) "
    f"![FastAPI]({B}FastAPI-Async-009688?logo=fastapi&logoColor=white) "
    f"![SQLite]({B}SQLite-Storage-003B57?logo=sqlite&logoColor=white) "
    f"![ETL]({B}Pipeline-Automated-2EA043)\n\n"
    "> 🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)\n\n"
    "**Hunterjob** is a full-stack automated job and freelance aggregation platform engineered with **Python**, **FastAPI**, and **SQLite**. It continuously harvests remote software engineering vacancies and freelance contracts from heterogeneous REST APIs and RSS/XML feeds, normalizes salary and tag metadata, eliminates cross-source duplicates, and serves a fast interactive filtering dashboard.\n\n"
    "---\n\n"
    "## 🚀 Key Features\n\n"
    "- **Multi-Source API & RSS Ingestion (`parsers/`)**\n"
    "  - Concurrent HTTP/XML scrapers with custom SSL context handling, rotating User-Agents, and fault-tolerant retry backoff.\n"
    "  - Parses structured JSON endpoints alongside unstructured HTML/RSS feeds into a unified vacancy schema.\n"
    "- **Smart Deduplication & Normalization (`database.py`)**\n"
    "  - Canonical URL hashing and title/company fingerprinting prevent duplicate listings across multiple job boards.\n"
    "  - Indexed SQLite persistence supports instant full-text keyword queries, stack tag filtering, and bookmark states.\n"
    "- **Interactive Web Dashboard & REST API (`app.py` & `static/`)**\n"
    "  - High-concurrency FastAPI backend exposing filterable JSON endpoints and a responsive single-page search UI.\n"
    "  - One-click favorite/archive toggles, source badges, and direct application links.\n"
    "- **Background Scheduler & Health Monitoring**\n"
    "  - Periodic background refresh loops keep listings fresh without blocking user requests.\n\n"
    "---\n\n"
    "## 🏗 System Architecture\n\n"
    "| Layer | Component | Responsibility |\n"
    "| :--- | :--- | :--- |\n"
    "| **Web & API Gateway** | `app.py` | FastAPI application, REST endpoints, query pagination, and static asset serving |\n"
    "| **Ingestion & Scrapers** | `parsers/` | Source-specific API/RSS extractors, HTML cleaners, and rate-limit controllers |\n"
    "| **Persistence & Dedup** | `database.py` | SQLite schema management, indexing, URL hash deduplication, and bookmark storage |\n"
    "| **Frontend Dashboard** | `static/` | Lightweight responsive UI for live search, tag filtering, and vacancy inspection |\n\n"
    "---\n\n"
    "## 🛠 Quick Start\n\n"
    "### 1. Clone & Install Dependencies\n\n"
    f"{F}bash\ngit clone {U}Hunterjob.git\ncd Hunterjob\npython -m venv .venv\n.venv\\Scripts\\activate\npip install -r requirements.txt\n{F}\n\n"
    "### 2. Configure Environment\n\n"
    "Create a `.env` file in the project root:\n\n"
    f"{F}env\nAPP_HOST=127.0.0.1\nAPP_PORT=8000\nDB_PATH=hunterjob.db\nFETCH_INTERVAL_MIN=30\n{F}\n\n"
    "### 3. Run the Server\n\n"
    f"{F}bash\npython app.py\n{F}\n\n"
    "Open `http://127.0.0.1:8000` in your browser to explore aggregated vacancies.\n\n"
    "---\n\n"
    "## 📂 Project Structure\n\n"
    f"{F}text\n{tree_txt}\n{F}\n"
)

if proj.exists():
    (proj / "README.md").write_text(readme, encoding="utf-8")
