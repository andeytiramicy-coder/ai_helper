# AI Code Factory (`ai_helper`)

# AI Code Factory — Deterministic AI Coding That Never Breaks Your Working Files

Build multi-project software step-by-step, function by function, using free browser sessions (Gemini, ChatGPT, Qwen) or APIs—with strict AST checks, automatic backups, step logs, `.jar` packaging, and remote mobile control.

👉 **[Interactive Visual Guide & Walkthrough](ССЫЛКА_НА_ТВОЙ_САЙТ_С_ГАЙДОМ)**


<!-- TODO: Replace with actual 15-20s demo GIF or screenshot of Desktop Hub + Browser Bridge -->
![AI Code Factory Demo](docs/demo_preview.gif)

---

## Key Features

* **Multi-Backend Worker Pool (`Gemini` + `ChatGPT` + `Qwen Chat`):** Routes code generation tasks across active browser sessions via a lightweight Tampermonkey userscript (`userscript/ai_helper_bridge.user.js`).
* **AST Syntax Gate (`validator.py`):** Parses every generated Python file through Python's `ast` module before disk writes, preventing broken syntax or truncated outputs from corrupting your codebase.
* **Atomic File Operations & Backups (`file_ops.py`):** Supports full file creation, appending, and targeted `SEARCH / REPLACE` patching with automatic snapshots in `.backups/`.
* **Self-Healing Runtime (`nudge_guard.py`, `recovery_guard.py`):** Detects stalled generations, unclosed protocol tags, or line-limit overflows and automatically instructs the LLM worker to retry or split large modules.
* **Unified Core (Autopilot + Watcher + Mobile Bridge):** `autopilot.py`, `task_watcher.py`, and `remote_bridge.py` operate as a single coordinated runtime—tracking active browser workers (`online`/`busy`/`cooldown`), auto-queuing syntax fixes on background audit failures, and streaming live state to `/panel` and `/screen`.
* **Task & Project Tracking (`tracker_excel.py`):** Syncs task states to SQLite (`tracker.db`) and Excel (`PROJECT_TRACKER.xlsx`) across multiple projects.
* **Bilingual Desktop Hub (`i18n.py` + `hub_ui.py` + `hub_views.py`):** Instant **RU / EN** interface localization inside **AI Control Center** with persistent language settings stored in `watcher_config.json` and dynamic UI updates.

---

## Unified Core Architecture

`ai_helper` runs as a single coordinated runtime combining three tightly coupled subsystems inside `autopilot.py`:

1. **Autopilot (`autopilot.py` + `engine.py` + `factory_kernel.py`):** Multi-threaded HTTP server (`ThreadingHTTPServer` on `:8765`) exposing `/step` for LLM workers, `/api/state`, `/api/tree`, and `/api/zip`, paired with an auto-queue loop (`STOP.flag` aware) and AST-gated file writer.
2. **Background Watcher (`task_watcher.py` + `watcher_config.json`):** Continuous background daemon (`watch_loop`) auditing all repositories under `C:\Projects`, auto-initializing Git/environments, checking Python syntax across files, and running smoke tests (`check_api.py`, `test.py`, `verify.py`) with live status persisted to `watcher_status.json`.
3. **Mobile Bridge & Remote Screen (`remote_bridge.py` + `remote_screen.py` + `net_beacon.py`):** PIN-protected device binding (`Set-Cookie` / `X-Dev-Token`), PWA mobile control panel (`/panel`, `/manifest.json`), live JPEG desktop streaming (`/screen`, `/api/shot`), and automated tunnel publishing.

```text
+-------------------------------------------------------------------+

|              Remote & Local Control Layer                         |
|   desktop_hub.py (GUI)  <--->  Mobile PWA (/panel & /screen)      |
|   remote_bridge.py (PIN/Device Auth)  |  net_beacon.py (Tunnel)   |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+

|               Unified Core Runtime (autopilot.py :8765)           |
|  +-----------------------------+-------------------------------+  |
|  |   Autopilot & Queue Engine  |      Background Watcher       |  |
|  | engine.py | factory_kernel  | task_watcher.py (watch_loop)  |  |
|  | task_queue.py | api_actions | watcher_status.json / Smoke   |  |
|  +-----------------------------+-------------------------------+  |
+---------------------------------+---------------------------------+
                                  |
                  HTTP POST /step (Poll & Result)
                                  |
          +-----------------------+-----------------------+
          v                       v                       v
+-------------------+   +-------------------+   +-------------------+

|  Worker 1: Gemini |   | Worker 2: ChatGPT |   |  Worker 3: Qwen   |
| (gemini.google)   |   |   (chatgpt.com)   |   |  (chat.qwen.ai)   |
+-------------------+   +-------------------+   +-------------------+
          \                       |                       /
           +----------------------+----------------------+
                                  |
                                  v
+-------------------------------------------------------------------+

|              Validation & Safe Persistence Layer                  |
|   validator.py (AST Gate)  --->  file_ops.py (.backups/ + Write)  |
+-------------------------------------------------------------------+
```

---

## Quickstart (2-Minute Setup)

### 1. Install the Browser Bridge (1-Click Tampermonkey Setup)
1. Install the [Tampermonkey](https://tampermonkey.net) browser extension (Chrome, Edge, or Firefox).
2. Click the direct raw userscript link to install in one click:
   **[Install `ai_helper_bridge.user.js`](https://githubusercontent.com)**
3. Open an active tab in **Gemini**, **ChatGPT**, or **Qwen Chat** — the worker registers automatically with `http://localhost:8765/step`.

### 2. Launch the Local Factory
Clone the repository and start the unified server:

```bash
git clone https://github.com
cd ai_helper
python autopilot.py
```

The unified runtime starts on `http://localhost:8765/panel` (with Remote Screen at `/screen`), launches `watch_loop` in the background, and publishes the remote tunnel via `net_beacon.py`.

---

## Core Modules

| Module | Responsibility |
| :--- | :--- |
| `autopilot.py` | Unified HTTP server (`:8765`), `/step` bridge, `/api/*` endpoints, and auto-queue daemon |
| `engine.py` | Task queue execution, protocol parser (`READ`, `CREATE`, `PATCH`, `APPEND`), and worker tracking |
| `factory_kernel.py` | Core autonomous build loop and multi-project context management |
| `task_watcher.py` | Background multi-repo auditor (`watch_loop`), syntax checker, and smoke test runner |
| `remote_bridge.py` | PIN authentication, device binding, and access control for remote mobile clients |
| `remote_screen.py` | Live desktop JPEG capture (`/api/shot`) and browser viewer (`/screen`) |
| `net_beacon.py` | Public tunnel launcher and endpoint publisher for off-network mobile access |
| `validator.py` | Markdown stripping, protocol tag verification, line-count guard, and Python `ast` gate |
| `file_ops.py` | Atomic file writes, `SEARCH / REPLACE` patching, and `.backups/` snapshots |
| `desktop_hub.py` | Native desktop GUI hub for prompt dispatch, folder selection, and live build logs |
| `tracker_excel.py` | SQLite and Excel (`PROJECT_TRACKER.xlsx`) task synchronization |
| `userscript/ai_helper_bridge.user.js` | Tampermonkey multi-backend client (`Gemini`, `ChatGPT`, `Qwen Chat`) |

---

## Running Tests

```bash
pytest -v
```

---

## License

MIT License — feel free to explore, fork, and adapt for your own local AI workflows.
