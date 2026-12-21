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
* **Desktop Control Center & Mobile Bridge (`desktop_hub.py`, `autopilot.py`, `remote_bridge.py`):** Manage task queues, inspect live logs, and monitor builds from both a native desktop hub and a PIN-protected mobile web panel (`/panel`, `/screen`).
* **Task & Project Tracking (`tracker_excel.py`, `task_watcher.py`):** Syncs task states to SQLite (`tracker.db`) and Excel (`PROJECT_TRACKER.xlsx`) while running background project audits.

---

## System Architecture

```text
+-------------------------------------------------------------------+

|                  AI Control Center (Desktop / Mobile)             |
|            desktop_hub.py  <--->  autopilot.py (:8765)            |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+

|                 Orchestrator & Queue Engine                       |
|       engine.py  |  factory_kernel.py  |  task_queue.py           |
+---------------------------------+---------------------------------+
                                  |
                  HTTP /step Poll & Result Bridge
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
2. Click the raw userscript link to install in one click:
   **[Install `ai_helper_bridge.user.js`](https://githubusercontent.com)**
3. Open an active tab in **Gemini**, **ChatGPT**, or **Qwen Chat** — the worker registers automatically with the local server.

### 2. Launch the Local Factory (Windows 1-Click)
Clone the repository and run the automated setup script:

```bash
git clone https://github.com
cd ai_helper
install_and_run.bat
```

The script automatically creates a `.venv`, installs dependencies, generates `.env` from `.env.example`, and launches both `autopilot.py` (port `8765`) and `desktop_hub.py`.

---

## Core Modules

| Module | Responsibility |
| :--- | :--- |
| `autopilot.py` | Local HTTP server (`:8765`), `/step` worker bridge endpoint, and mobile web panel |
| `engine.py` | Task queue execution, protocol command parser, and multi-project switching |
| `factory_kernel.py` | Core autonomous build loop and multi-project scheduling |
| `validator.py` | Markdown stripping, protocol tag verification, line-count guard, and Python `ast` gate |
| `file_ops.py` | Safe file creation, `SEARCH / REPLACE` patching, and `.backups/` versioning |
| `desktop_hub.py` | Native desktop GUI hub for prompt dispatch, folder selection, and live build logs |
| `remote_bridge.py` | Device binding and PIN authentication for remote mobile access |
| `tracker_excel.py` | SQLite and Excel (`PROJECT_TRACKER.xlsx`) task synchronization |
| `userscript/ai_helper_bridge.user.js` | Tampermonkey multi-backend client (`Gemini`, `ChatGPT`, `Qwen Chat`) |
| `tests/test_validator.py` | `pytest` suite covering AST syntax checks and protocol validation |

---

## Running Tests

```bash
pytest -v
```

---

## License

MIT License — feel free to explore, fork, and adapt for your own local AI workflows.
