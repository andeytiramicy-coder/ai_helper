from pathlib import Path

F = chr(96) * 3
ROOT = Path(r"C:\Projects\verblume-v2")

def build_tree(base: Path) -> str:
    ignore = {
        ".git", "node_modules", "__pycache__", ".venv", "venv",
        ".next", "dist", "build", ".idea", ".vscode", ".pytest_cache",
    }
    if not base.exists():
        return (
            "verblume-v2/\n"
            "├── frontend/\n"
            "│   ├── src/\n"
            "│   │   ├── components/\n"
            "│   │   ├── pages/\n"
            "│   │   └── services/\n"
            "│   └── package.json\n"
            "├── backend/\n"
            "│   ├── app/\n"
            "│   │   ├── api/\n"
            "│   │   ├── models/\n"
            "│   │   └── main.py\n"
            "│   └── requirements.txt\n"
            "└── docker-compose.yml"
        )
    lines = ["verblume-v2/"]
    def walk(directory: Path, prefix: str = "", depth: int = 0):
        if depth > 3:
            return
        entries = sorted(
            [p for p in directory.iterdir() if p.name not in ignore and not p.name.endswith(".pyc")],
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

CONTENT = f"""# Verblume v2 — Literary Publishing Platform & Social Reader

![TypeScript](https://shields.io)
![Python Async API](https://shields.io)
![Architecture](https://shields.io)
![Status](https://shields.io)

> **Modern full-stack literary publishing ecosystem and social reading platform.** Built with a strongly typed **TypeScript** frontend and an asynchronous **Python** REST/WebSocket backend, enabling authors to serialize manuscripts, readers to annotate chapters in real time, and communities to curate serialized fiction and poetry.

---

## Key Features

- **Distraction-Free Studio & Chapter Editor:** Rich-text and Markdown manuscript authoring workspace with autosave drafts, chapter versioning, word-count telemetry, and scheduled publishing pipelines.
- **Immersive Social Reader Experience:** Customizable typography (serif/sans fonts, line spacing, sepia/dark themes), persistent reading progress sync across devices, and inline paragraph-level reactions and discussions.
- **Asynchronous Python API Core:** Non-blocking I/O backend architecture handling concurrent feed pagination, full-text discovery queries, JWT authentication with refresh rotation, and background notification workers.
- **Social Graph & Curated Reading Lists:** Author subscriptions, reader bookshelves (`Reading`, `Completed`, `Favorites`), tag/genre taxonomy filtering, and algorithmic trending/discovery shelves.
- **Moderation, Visibility & Access Controls:** Granular work visibility states (`Draft`, `Unlisted`, `Subscribers-Only`, `Published`), content warnings, rate-limited commenting, and automated spam filtering.
- **End-to-End Type Safety:** Shared domain contracts between TypeScript client DTOs and Python Pydantic schemas ensuring predictable payload validation and zero-drift API evolution.

---

## Architecture

| Layer / Tier | Stack & Modules | Core Responsibilities |
| :--- | :--- | :--- |
| **Client Presentation UI** | TypeScript, React / Next.js / Vite | Renders reader views, studio editor, user profiles, bookshelves, and responsive dark/sepia themes. |
| **Client State & API SDK** | TypeScript Typed Fetch / Query Cache | Manages optimistic UI updates, token refresh interceptors, debounced autosave, and local reading offsets. |
| **API Gateway & Routing** | Python Async Web Framework (FastAPI / aiohttp) | Exposes versioned REST endpoints (`/api/v1/...`), OpenAPI docs, CORS policies, and request rate limiting. |
| **Auth & Security Layer** | JWT (Access + Refresh), Password Hashing | Handles user registration, session validation, role-based permissions, and author ownership guards. |
| **Domain & Publishing Service** | Async Python Service Layer | Orchestrates book/chapter lifecycle, slug generation, reading time estimation, and feed ranking. |
| **Persistence & Search** | Async ORM / SQLite / PostgreSQL | Stores relational entities (users, works, chapters, comments, bookmarks) with indexed full-text search. |
| **Media & Asset Storage** | Local / S3-Compatible Object Storage | Processes and serves book cover artwork, author avatars, and exported EPUB/Markdown bundles. |

---

## API & Data Model

### Core Domain Entities

- **User / Author:** `id`, `username`, `display_name`, `bio`, `avatar_url`, `role`, `created_at`
- **Work (Book / Anthology):** `id`, `author_id`, `title`, `slug`, `synopsis`, `cover_url`, `status`, `tags[]`, `stats`
- **Chapter:** `id`, `work_id`, `chapter_number`, `title`, `content_md`, `word_count`, `published_at`
- **Interaction & Social:** `Bookmark` (reading position), `Reaction` (likes/inline notes), `Comment` (threaded), `Follow`

### Representative REST Endpoints

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/login` | Public | Authenticates credentials and issues access/refresh token pair. |
| `GET` | `/api/v1/works` | Public | Lists published works with cursor/page pagination, tag filters, and sorting. |
| `POST` | `/api/v1/works` | Author | Creates a new literary work container with metadata and cover reference. |
| `GET` | `/api/v1/works/{{slug}}/chapters/{{num}}` | Public / Guarded | Fetches rendered chapter payload alongside next/previous navigation links. |
| `PUT` | `/api/v1/chapters/{{id}}` | Author | Updates chapter draft content, recalculates word count, or toggles publication. |
| `POST` | `/api/v1/chapters/{{id}}/comments` | Authenticated | Appends a chapter-level or paragraph-anchored reader comment. |
| `PATCH` | `/api/v1/library/progress` | Authenticated | Persists reader scroll/paragraph progress for cross-device resume. |

---

## Quick Start

### 1. Backend Setup (Async Python API)

{F}bash
cd backend
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
{F}

### 2. Frontend Setup (TypeScript Client)

{F}bash
cd frontend
npm install
npm run dev
{F}

### 3. Environment Variables

Configure `.env` files in both `backend/` and `frontend/` before launching:

{F}ini
# backend/.env
DATABASE_URL=sqlite+aiosqlite:///./verblume.db
JWT_SECRET_KEY=change_me_in_production
CORS_ORIGINS=http://localhost:3000,http://localhost:5173

# frontend/.env
VITE_API_BASE_URL=http://localhost:8000/api/v1
{F}

---

## Project Structure

{F}text
{TREE_BLOCK}
{F}

---

## Development Notes

- **Async Database Discipline:** All database queries and external I/O inside the Python backend must remain non-blocking (`async`/`await`) to prevent event-loop stalls during concurrent chapter reads.
- **Typography & Accessibility:** Reader themes preserve WCAG AA contrast ratios across Light, Sepia, and Dark modes while respecting user font-size overrides.
"""

target = ROOT / "README.md"
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(CONTENT.strip() + "\n", encoding="utf-8")
lines = target.read_text(encoding="utf-8").splitlines()
print(f"Written {len(lines)} lines to {target}")
