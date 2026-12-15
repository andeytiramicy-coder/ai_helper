from pathlib import Path

F = chr(96) * 3

CONTENT = f"""# Builders Parser & Automated Outreach Suite

![Python](https://shields.io)
![Playwright](https://shields.io)
![SQLite](https://shields.io)
![Outreach](https://shields.io)

> **End-to-end B2B lead intelligence and outreach automation engine** designed for the construction, renovation, and building materials sectors. Combines resilient multi-source directory scraping, domain infrastructure verification, and personalized multi-account SMTP/IMAP email campaigns.

---

## Key Features

- **Multi-Source Directory Extraction:** Automates collection of construction contractors, suppliers, architects, and developers using Playwright headless/headed browser sessions with persistent cookies, randomized human-like jitter, and automatic pagination handling.
- **Deep Contact Enrichment:** Crawls target corporate websites to discover hidden `mailto:` links, contact pages, phone numbers, INN/OGRN tax identifiers, and social messengers (Telegram, WhatsApp).
- **DNS & MX Deliverability Gatekeeper:** Validates every extracted email address prior to dispatch by checking syntax rules, domain A/AAAA resolution, MX mail exchanger records, and disposable/role-based blacklists to protect sender reputation.
- **Transactional SQLite Lead Vault:** Stores companies, contacts, verification statuses, and outreach logs in a normalized SQLite database (`WAL` mode enabled) with strict deduplication by domain, INN, and normalized email.
- **Automated SMTP/IMAP Outreach Engine:** Executes throttled B2B email sequences with Spintax template randomization, custom attachment support, warm-up rate limits, and automated bounce/reply detection via IMAP polling.
- **Structured Multi-Format Reporting:** Exports segmented, campaign-ready lead lists into formatted `.xlsx` workbooks (with auto-fitted columns and status styling) and `.csv` dumps for seamless CRM import.

---

## Architecture

| Layer / Module | Primary File(s) | Core Responsibility |
| :--- | :--- | :--- |
| **CLI & Orchestrator** | `main.py`, `config.py` | Parses CLI arguments, loads `.env` credentials, initializes logging, and coordinates pipeline stages (`scrape`, `enrich`, `verify`, `send`, `export`). |
| **Browser & Scraper Engine** | `scraper/browser.py`, `scraper/directories.py` | Manages Playwright browser contexts, anti-bot stealth headers, proxy rotation, and DOM selectors for construction directories. |
| **Website Contact Enricher** | `scraper/enricher.py`, `utils/extractors.py` | Visits company domains asynchronously, extracts emails/phones/tax IDs via regex & DOM traversal, and normalizes corporate metadata. |
| **DNS / MX Validator** | `verifier/dns_checker.py` | Performs asynchronous DNS lookups (`dnspython`) to confirm active MX records and filter invalid or high-risk domains before mailing. |
| **Persistence & Deduplication** | `storage/database.py`, `storage/models.py` | Manages SQLite schema migrations, idempotent upserts, lead state transitions (`new` -> `verified` -> `contacted` -> `replied`), and query filters. |
| **SMTP Dispatch & Spintax** | `outreach/mailer.py`, `outreach/templates.py` | Renders personalized Spintax subjects/bodies, rotates SMTP sender accounts, enforces daily quotas, and handles TLS/SSL connections. |
| **IMAP Bounce & Reply Tracker** | `outreach/imap_sync.py` | Polls sender inboxes for `DSN` bounce notifications and prospect replies, automatically halting follow-ups for engaged or invalid leads. |
| **Excel & CSV Exporter** | `exporter/report_builder.py` | Generates multi-sheet `.xlsx` reports (`openpyxl`) and UTF-8 BOM `.csv` exports filtered by region, niche, and verification status. |

---

## Quick Start

### 1. Environment Setup

Clone the repository, create an isolated virtual environment, and install Python dependencies along with Playwright Chromium binaries:

{F}bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
playwright install chromium
{F}

### 2. Configuration

Copy the environment template and configure your proxy endpoints, DNS resolvers, and SMTP/IMAP credentials:

{F}bash
copy .env.example .env
{F}

Edit `.env` with your operational parameters:

{F}ini
# Database & Export Paths
DB_PATH=data/builders_leads.db
EXPORT_DIR=exports

# Scraper & Proxy Settings
HEADLESS=true
REQUEST_DELAY_MIN=2.5
REQUEST_DELAY_MAX=6.0
PROXY_URL=http://user:pass@host:port

# SMTP / IMAP Outreach Credentials
SMTP_HOST=https://example.com
SMTP_PORT=465
IMAP_HOST=https://example.com
IMAP_PORT=993
SENDER_EMAIL=outreach@yourdomain.com
SENDER_PASSWORD=your_app_password
DAILY_SEND_LIMIT=80
{F}

### 3. Running the Pipeline

Execute individual pipeline stages or run the complete workflow from discovery to export:

{F}bash
# 1. Scrape construction directories by category and region
python main.py scrape --category "general-contractors" --region "moscow" --pages 25

# 2. Crawl company websites to extract emails and tax IDs
python main.py enrich --concurrency 10

# 3. Validate extracted domains via DNS/MX records
python main.py verify

# 4. Launch throttled SMTP outreach campaign with Spintax template
python main.py outreach --template templates/b2b_offer.txt --limit 50

# 5. Sync IMAP replies/bounces and export clean Excel/CSV reports
python main.py sync-imap
python main.py export --format xlsx --only-verified
{F}

---

## Project Structure

{F}text
builders_parser/
├── main.py                  # Unified CLI entry point and pipeline dispatcher
├── config.py                # Environment loader, rate limits, and path constants
├── requirements.txt         # Pinned Python dependencies
├── .env.example             # Configuration template for SMTP/IMAP and proxies
├── scraper/
│   ├── __init__.py
│   ├── browser.py           # Playwright lifecycle, stealth settings, and session management
│   ├── directories.py       # Catalog parsers for B2B construction portals
│   └── enricher.py          # Corporate website crawler for emails, phones, and INN
├── verifier/
│   ├── __init__.py
│   └── dns_checker.py       # Asynchronous DNS A/MX record validation and domain filtering
├── storage/
│   ├── __init__.py
│   ├── database.py          # SQLite connection pool, WAL setup, and upsert queries
│   └── models.py            # Dataclasses and schema definitions for leads and campaigns
├── outreach/
│   ├── __init__.py
│   ├── mailer.py            # Multi-account SMTP sender with throttling and retry logic
│   ├── imap_sync.py         # Automated bounce parser and prospect reply detector
│   └── templates.py         # Spintax engine and dynamic variable substitution
├── exporter/
│   ├── __init__.py
│   └── report_builder.py    # Styled Excel (.xlsx) and CSV report generator
├── templates/
│   └── b2b_offer.txt        # Sample Spintax outreach template
└── utils/
    ├── __init__.py
    ├── extractors.py        # Regex patterns for emails, phones, and INN/OGRN
    └── logger.py            # Structured console and rotating file logger
{F}

---

## Operational Notes

- **Deliverability Hygiene:** Always run `python main.py verify` before starting an outreach batch to eliminate dead domains and protect sender domain reputation.
- **Rate Limiting:** Keep `DAILY_SEND_LIMIT` conservative on newly warmed domains and randomize delays between consecutive SMTP dispatches.
- **Compliance:** Ensure all B2B outreach templates include clear sender identification and an opt-out mechanism in accordance with applicable commercial messaging regulations.
"""

target = Path(r"C:\Projects\builders_parser\README.md")
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(CONTENT.strip() + "\n", encoding="utf-8")
lines = target.read_text(encoding="utf-8").splitlines()
print(f"Written {len(lines)} lines to {target}")
