from pathlib import Path

F = chr(96) * 3
ROOT = Path(r"C:\Projects\Verblume")

def build_tree(base: Path) -> str:
    ignore = {
        ".git", "__pycache__", ".venv", "venv", "node_modules",
        ".idea", ".vscode", ".pytest_cache", "instance",
    }
    if not base.exists():
        return (
            "Verblume/\n"
            "├── app.py\n"
            "├── requirements.txt\n"
            "├── static/\n"
            "│   ├── sw.js\n"
            "│   ├── manifest.json\n"
            "│   ├── css/\n"
            "│   └── js/\n"
            "└── templates/\n"
            "    └── index.html"
        )
    lines = ["Verblume/"]
    def walk(directory: Path, prefix: str = "", depth: int = 0):
        if depth > 3:
            return
        entries = sorted(
            [p for p in directory.iterdir() if p.name not in ignore and not p.name.endswith((".pyc", ".db", ".sqlite", ".sqlite3"))],
            key=lambda p: (p.is_file(), p.name.lower()),
        )
        for idx, entry in enumerate(entries):
            is_last = idx == len(entries) - 1
            connector = "└── " if is_last else "├── "
            lines.append(f"{prefix}{connector}{entry.name}{'/' if entry.is_dir() else ''}")
            if entry.is_dir():
                walk(entry, prefix + ("    " if is_last else "│   "), depth + 1)
    walk(base)
    return "\n".join(lines)

TREE_BLOCK = build_tree(ROOT)

CONTENT = f"""# Verblume — Offline-Capable Literary Progressive Web App (PWA)

![JavaScript ES6+](https://shields.io)
![Python Flask](https://shields.io)
![SQLite](https://shields.io)
![Offline PWA](https://shields.io)

> **Offline-first Literary Progressive Web App (PWA) & Social Reading Hub** engineered with Vanilla **JavaScript**, **Service Workers**, **Python Flask**, and **SQLite**. Combines cached offline book reading, a community post feed, integrated direct messaging, and an embedded AI literary assistant inside an installable cross-device web application.

---

## Key Features

- **Offline Book Reader & Service Worker Caching:** Precaches core UI shells, stylesheets, and downloaded book chapters via `Service Worker` + `Cache Storage` / `IndexedDB`, allowing seamless reading and bookmarking without an active internet connection.
- **Social Literary Feed & Publishing:** Enables authors and readers to publish essays, book reviews, excerpts, and reading updates with likes, threaded comments, and tag-based discovery.
- **Integrated Direct Messenger:** Provides real-time / polling direct messaging between readers and authors with unread counters, conversation history in SQLite, and offline message queuing.
- **Embedded AI Literary Assistant:** Offers an interactive AI companion accessible directly inside the reader and workspace for plot summaries, stylistic feedback, character brainstorming, and passage explanations.
- **Installable Cross-Platform PWA:** Ships with a complete `manifest.json`, adaptive app icons, splash metadata, and responsive mobile-first layouts so users can install Verblume natively on desktop, Android, and iOS.
- **Lightweight Python Flask & SQLite Backend:** Self-contained server architecture with zero external database daemons required, using parameterized SQLite queries, session authentication, and clean JSON REST endpoints.

---

## Architecture

| Layer / Component | Technologies | Core Responsibilities |
| :--- | :--- | :--- |
| **PWA Shell & Manifest** | HTML5, CSS3, `manifest.json` | Defines installability metadata, viewport rules, adaptive themes (Light / Sepia / Dark), and responsive navigation. |
| **Service Worker (`sw.js`)** | Cache API, Fetch Interceptor | Implements `Cache-First` static asset delivery, `Network-First` API fallback, and offline chapter persistence. |
| **Client Application Logic** | Modular Vanilla JavaScript | Drives SPA view transitions, offline reader state, feed rendering, messenger threads, and AI chat drawers. |
| **Flask Web & API Server** | Python 3, Flask, Werkzeug | Serves templates/static bundles, authenticates user sessions, and routes REST requests (`/api/...`). |
| **Social & Messenger Service** | Python Domain Modules, JSON | Manages posts, comments, reactions, user profiles, and peer-to-peer direct message threads. |
| **AI Assistant Gateway** | Python HTTP Client / LLM Adapter | Forwards reader prompts and selected text context to the configured AI provider and streams/returns formatted replies. |
| **SQLite Persistence Layer** | `sqlite3` (Relational Schema) | Stores users, books, chapters, reading progress, social posts, chat messages, and AI conversation logs. |

---

## Quick Start

### 1. Environment & Dependencies

{F}bash
cd C:\\Projects\\Verblume
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
{F}

### 2. Configuration

Configure environment variables (or `.env` in the project root) for session security and the AI assistant endpoint:

{F}ini
FLASK_APP=app.py
FLASK_ENV=development
SECRET_KEY=replace_with_random_secret_key
DATABASE_PATH=verblume.db

# AI Literary Assistant Backend (Ollama or OpenAI-compatible)
AI_API_URL=http://localhost:11434/api/chat
AI_API_KEY=your_api_key_if_required
AI_MODEL=llama3.2
{F}

### 3. Launch the Application

{F}bash
python app.py
{F}

Open `http://127.0.0.1:5000` in Chrome, Edge, or Safari. Click the **Install App** icon in the browser address bar to install Verblume as a standalone desktop or mobile PWA.

---

## Core Functional Modules

| Module | Offline Support | Primary Capabilities |
| :--- | :--- | :--- |
| **Library & Reader** | Full (Cached Chapters) | Chapter pagination, font/theme customization, saved reading position, and offline book shelf. |
| **Community Feed** | Read Cached Posts | Rich literary posts, book recommendations, likes, nested comments, and author profiles. |
| **Direct Messenger** | Queue / Sync on Reconnect | 1-on-1 reader/author chats, message timestamps, and unread notification badges. |
| **AI Assistant** | Requires Network / Local LLM | Contextual Q&A on selected book passages, writing prompts, and synopsis generation. |

---

## Project Structure

{F}text
{TREE_BLOCK}
{F}

---

## Operational Notes

- **Service Worker Cache Updates:** When modifying frontend JavaScript or CSS assets, increment the `CACHE_NAME` version string inside `sw.js` so browsers purge stale bundles on reload.
- **HTTPS Requirement for PWA:** `Service Workers` work out of the box on `localhost` / `127.0.0.1`; for LAN or production deployments, serve Verblume behind TLS (`HTTPS`).
"""

target = ROOT / "README.md"
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(CONTENT.strip() + "\n", encoding="utf-8")
lines = target.read_text(encoding="utf-8").splitlines()
print(f"Written {len(lines)} lines to {target}")
