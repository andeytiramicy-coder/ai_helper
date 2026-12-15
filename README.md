# 🎯 HunterJob Global — Automated Job Aggregator & AI Proposal Generator

[![Python](https://shields.io)](https://python.org)
[![FastAPI](https://shields.io)](https://tiangolo.com)
[![SQLite](https://shields.io)](https://sqlite.org)
[![LLM](https://shields.io)](#ai-cover-letter-generator)

🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)

An automated **job market & freelance aggregator** paired with a **local LLM cover-letter generator**, built on **Python**, **FastAPI**, and **SQLite**. Designed to continuously scrape vacancies and freelance orders, match them against your developer portfolio, and streamline one-click applications.

---

## 🚀 Key Features

- **Multi-Source Background Scrapers** — parallel workers continuously fetch and deduplicate openings from **HeadHunter (HH.ru)**, **Kwork**, **FL.ru**, and **Habr Freelance**.
- **AI Cover Letter Generator** — integrates with local LLMs (**Ollama**) to analyze each job description and automatically draft tailored proposals highlighting relevant projects from your portfolio.
- **High-Speed Triage Dashboard** — dark-mode web interface (`FastAPI` + vanilla JS) with instant region filtering (`All`, `CIS / Russia`, `Global / US`), one-click clipboard copy, and proposal regeneration.
- **Keyboard-Driven Workflow** — process dozens of leads per minute using built-in hotkeys (`Space` to apply & open URL, `→` to skip).
- **Zero-Config SQLite Persistence** — self-initializing `data/hunterjob.db` storage with URL deduplication, status tracking (`new`, `applied`, `skipped`), and thread-safe connection handling.

---

## 🏗️ Architecture

| Component | File(s) | Responsibility |
| :--- | :--- | :--- |
| **Web Server & REST API** | `app.py` | FastAPI endpoints (`/api/jobs`, `/api/apply`, `/api/skip`, `/api/regenerate`) and background loop lifecycle |
| **Scraper Workers** | `parsers/` / scraper modules | Multi-threaded HTTP/RSS/HTML collectors for HH.ru, Kwork, FL.ru, and Habr Freelance |
| **Database Layer** | `database.py` | Thread-safe SQLite connection manager (`data/hunterjob.db`), schema migrations, and queue queries |
| **AI Proposal Engine** | LLM client module | Prompts local Ollama models with job specs + portfolio context to generate personalized cover letters |
| **Frontend UI** | `static/index.html`, `static/mini.js` | Lightweight single-page triage card UI with real-time counters and keyboard listeners |

---

## ⌨️ Keyboard Shortcuts

| Key | Action |
| :--- | :--- |
| `Space` | Copy generated proposal, mark job as applied, and open source listing in browser |
| `→` (Right Arrow) | Skip current listing and advance to the next item in queue |

---

## 🛠️ Quick Start

### 1. Clone & Install Dependencies
```bash
git clone https://github.com
cd Hunterjob
pip install fastapi uvicorn
```

### 2. Run the Application
```bash
python app.py
```

### 3. Open the Dashboard
Navigate to **`http://127.0.0.1:8000`** in your browser. Background scrapers will start populating the queue automatically.
