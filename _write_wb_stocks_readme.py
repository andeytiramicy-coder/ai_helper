from pathlib import Path

F = chr(96) * 3
ROOT = Path(r"C:\Projects\wb_stocks_service")

def build_tree(base: Path) -> str:
    ignore = {
        ".git", "__pycache__", ".venv", "venv", ".idea", ".vscode",
        ".pytest_cache", ".mypy_cache", "logs", "data",
    }
    if not base.exists():
        return (
            "wb_stocks_service/\n"
            "├── app/\n"
            "│   ├── main.py\n"
            "│   ├── config.py\n"
            "│   ├── api/\n"
            "│   ├── services/\n"
            "│   └── storage/\n"
            "├── requirements.txt\n"
            "└── .env.example"
        )
    lines = ["wb_stocks_service/"]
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

CONTENT = f"""# Wildberries Stocks & Inventory Analytics Microservice

![Python](https://shields.io)
![Asyncio](https://shields.io)
![REST API](https://shields.io)
![Wildberries API](https://shields.io)

> **Asynchronous Wildberries Warehouse & Inventory Analytics Microservice built on Python `asyncio`.** Continuously polls WB Marketplace/Statistics APIs across fulfillment warehouses, computes SKU turnover velocity and days-of-supply (`DOS`), dispatches low-stock alerts, and exposes a clean REST API for BI dashboards and ERP integrations.

---

## Key Features

- **Asynchronous Warehouse Polling Engine:** Fetches multi-warehouse stock snapshots (`FBO` / `FBS`), in-transit quantities, and order velocity concurrently via non-blocking HTTP clients with exponential backoff and rate-limit compliance.
- **Inventory Turnover & Days-of-Supply (`DOS`) Analytics:** Calculates rolling 7-day, 14-day, and 30-day average daily sales (`ADS`), stockout runway in days, and recommended replenishment volumes per SKU and warehouse.
- **Proactive Low-Stock & Anomaly Alerting:** Monitors critical SKU thresholds and sudden stock drops, pushing real-time notifications to Telegram chats or webhook endpoints with cooldown deduplication.
- **RESTful Analytics & Reporting Endpoints:** Exposes JSON endpoints for querying current warehouse balances, historical stock deltas, ABC/XYZ turnover classifications, and replenishment forecasts.
- **Idempotent Time-Series Persistence:** Records timestamped inventory snapshots in async relational/SQLite storage, enabling historical trend reconstruction and audit trails without duplicate entries.
- **Resilient Background Scheduler:** Runs periodic sync cycles on configurable intervals alongside the HTTP server, featuring graceful shutdown, structured JSON/console logging, and health-check probes.

---

## Architecture

| Component / Layer | Module Responsibility | Technical Stack & Flow |
| :--- | :--- | :--- |
| **REST API Gateway** | Exposes `/health`, `/stocks`, `/analytics/turnover`, and `/alerts` endpoints with query filtering and pagination. | Python `asyncio`, FastAPI / aiohttp, Pydantic DTOs |
| **Background Sync Scheduler** | Triggers periodic stock & sales ingestion jobs, prevents overlapping runs, and handles graceful cancellation. | `asyncio.Task`, Periodic Loop, State Lock |
| **Wildberries API Client** | Authenticates via WB API tokens, handles pagination/cursors, and retries HTTP `429`/`5xx` responses with jitter. | `aiohttp` / `httpx.AsyncClient`, Token Bucket |
| **Turnover & Forecast Engine** | Aggregates historical sales vs. available balances to compute `ADS`, turnover ratio, and `Days of Supply`. | Pure Python Analytics, Rolling Window Math |
| **Alert & Notification Dispatcher** | Evaluates SKU balances against warning/critical thresholds and dispatches deduplicated alerts to Telegram/Webhooks. | Async HTTP Notifier, Alert State Cache |
| **Async Persistence Repository** | Stores warehouse snapshots, SKU metadata, and alert history with indexed lookups by `nmId`, `barcode`, and `warehouseName`. | Async SQLite / PostgreSQL, Idempotent Upserts |
| **Configuration & Telemetry** | Loads `.env` secrets, validates numeric thresholds, and emits structured operational logs. | `pydantic-settings` / `dotenv`, Structured Logger |

---

## Configuration (`.env`)

Create a `.env` file in the project root (`C:\\Projects\\wb_stocks_service\\.env`) based on the parameters below:

{F}ini
# Wildberries API Credentials
WB_API_TOKEN=your_wildberries_statistics_or_marketplace_token
WB_API_BASE_URL=https://wildberries.ru

# HTTP Server & Database
APP_HOST=0.0.0.0
APP_PORT=8080
DATABASE_URL=sqlite+aiosqlite:///./wb_stocks.db

# Polling & Analytics Windows
POLL_INTERVAL_SECONDS=900
TURNOVER_WINDOW_DAYS=14
LOW_STOCK_DAYS_THRESHOLD=7
CRITICAL_STOCK_DAYS_THRESHOLD=3

# Alerting (Telegram / Webhook)
TELEGRAM_BOT_TOKEN=123456:ABC-DEF_your_bot_token
TELEGRAM_CHAT_ID=-1001234567890
ALERT_COOLDOWN_MINUTES=360
{F}

---

## Quick Start

### 1. Environment & Dependencies

{F}bash
cd C:\\Projects\\wb_stocks_service
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
{F}

### 2. Launch the Microservice

{F}bash
# Start REST API + asynchronous Wildberries stock poller
uvicorn app.main:app --host 0.0.0.0 --port 8080
{F}

### 3. Representative API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Service liveness check, last sync timestamp, and poller status. |
| `GET` | `/api/v1/stocks` | Current stock levels grouped by `nmId` (article), size, and warehouse. |
| `GET` | `/api/v1/analytics/turnover` | Calculated `ADS`, turnover rate, `Days of Supply`, and reorder recommendations. |
| `GET` | `/api/v1/alerts/low-stock` | Active SKUs falling below `LOW_STOCK_DAYS_THRESHOLD` or `CRITICAL_STOCK_DAYS_THRESHOLD`. |
| `POST` | `/api/v1/sync/trigger` | Manually triggers an immediate out-of-schedule Wildberries stock synchronization. |

---

## Project Structure

{F}text
{TREE_BLOCK}
{F}

---

## Operational Notes

- **WB API Rate Limits:** Wildberries Statistics endpoints enforce strict per-minute quotas (`429 Too Many Requests`). Keep `POLL_INTERVAL_SECONDS` at `>= 300` seconds in production and rely on built-in exponential backoff.
- **Zero-Sales Edge Cases:** SKUs with zero sales over `TURNOVER_WINDOW_DAYS` report `days_of_supply = null` (or `inf`) rather than raising division-by-zero errors, and are flagged separately as slow-moving inventory.
"""

target = ROOT / "README.md"
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(CONTENT.strip() + "\n", encoding="utf-8")
lines = target.read_text(encoding="utf-8").splitlines()
print(f"Written {len(lines)} lines to {target}")
