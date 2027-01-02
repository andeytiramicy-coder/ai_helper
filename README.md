[![AST & Integrity Check](https://github.com/andeytiramicy-coder/ai_helper/actions/workflows/ci.yml/badge.svg)](https://github.com/andeytiramicy-coder/ai_helper/actions/workflows/ci.yml)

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

## Quickstart (Step-by-Step Setup)

### 1. Clone the Repository & Launch the Factory
1. Open a terminal in `C:\Projects` (or your preferred workspace directory) and clone the repository:
   ```bash
   git clone https://github.com/andeytiramicy-coder/ai_helper.git
   cd ai_helper
   ```
2. Run **`install_and_run.bat`** (double-click in Explorer or run from terminal). It automatically creates/configures the Python environment, installs dependencies (`requirements.txt`), and launches **AI Control Center** (`desktop_hub.py` + `autopilot.py` + `task_watcher.py` + `remote_bridge.py`).
3. To switch the interface language in **AI Control Center**, click the **⚙️ Settings** icon in the top-right corner and select **`EN`** (or **`RU`** / **`ES`** / **`PT`**).

### 2. Install the Browser Bridge (Tampermonkey Setup)
1. Install the [Tampermonkey](https://tampermonkey.net) browser extension (Chrome, Edge, or Firefox).
2. Open the Tampermonkey Dashboard → **Utilities** (or **Create a new script**), import/paste **`userscript/ai_helper_bridge.user.js`** from the repository, and save it (or install via the [direct raw userscript link](https://githubusercontent.com)).
3. Open an active chat tab in **Gemini**, **ChatGPT**, or **Qwen Chat** — the worker registers automatically with `http://localhost:8765/step`.

### 3. Open the Web Control Panel
1. Open **`http://localhost:8765/panel`** in your browser (or use the LAN/tunnel URL printed in the startup console).
2. Enter the default access PIN **`1234`** (or the session PIN displayed in the startup console) to bind your device and manage tasks, files, and live desktop streaming (`/screen`).

---

## Core Modules

| Module | Responsibility |
| :--- | :--- |
| `autopilot.py` | Unified HTTP server (`:8765`), `/step` bridge, `/api/*` endpoints, and auto-queue daemon |
| `engine.py` | Task queue execution, protocol parser (`READ`, `CREATE`, `PATCH`, `APPEND`, `ADD_TASKS`), and worker tracking |
| `factory_kernel.py` | Core autonomous build loop and multi-project context management |
| `task_watcher.py` | Background multi-repo auditor (`watch_loop`), syntax/import checker, `pytest` runner, and smoke test runner |
| `code_indexer.py` | AST-based codebase map generator (`PROJECT_GUIDE.json`) and line-range file slicer (`read_file_slice`) |
| `detailed_logger.py` | Structured step-by-step execution logger and code context formatter |
| `remote_bridge.py` | PIN authentication, device binding, and access control for remote mobile clients |
| `remote_screen.py` | Live desktop JPEG capture (`/api/shot`) and localized browser viewer (`/screen`) |
| `net_beacon.py` | Public tunnel launcher and endpoint publisher for off-network mobile access |
| `validator.py` | Markdown stripping, protocol tag verification, line-count guard, and Python `ast` gate |
| `file_ops.py` | Atomic file writes, `SEARCH / REPLACE` patching, and `.backups/` snapshots |
| `desktop_hub.py` | Native desktop GUI hub (`hub_ui.py`, `hub_views.py`, `hub_actions.py`) with multi-language UI (`i18n.py`) |
| `tracker_excel.py` | SQLite and Excel (`PROJECT_TRACKER.xlsx`) task synchronization |
| `userscript/ai_helper_bridge.user.js` | Tampermonkey multi-backend client (`Gemini`, `ChatGPT`, `Qwen Chat`) |

---

## Running Tests

Run the core syntax and module import integrity suite manually (also executed automatically by `task_watcher.py` whenever core files change):

```bash
pytest tests/test_integrity.py -v
```

---

## License

MIT License — feel free to explore, fork, and adapt for your own local AI workflows.

## 📂 Архитектура проекта

```text
ai_helper/
├── _archive/
├── _archive_trash/
│   ├── _fix_hunterjob_db.py
│   ├── _fix_hunterjob_parsers.py
│   ├── _inspect_hunterjob.py
│   ├── _readme_p1.py
│   ├── _readme_p2.py
│   ├── _readme_profile.py
│   ├── _sync_gh_descriptions.py
│   ├── _translate_readmes.py
│   ├── _write_builders_readme.py
│   ├── _write_chaosvale_readme.py
│   ├── _write_exchange_readme.py
│   ├── _write_godot_souls_readme.py
│   ├── _write_my_bot_readme.py
│   ├── _write_swordtest_readme.py
│   ├── _write_twilightfox_readme.py
│   ├── _write_verblume_readme.py
│   ├── _write_verblume_v1_readme.py
│   ├── _write_wb_stocks_readme.py
│   ├── autopilot.py.bak2
│   ├── boot_crash.log
│   ├── browser_driver.py
│   ├── check_games.py
│   ├── engine.py.bak2
│   ├── fix_and_push_all.py
│   ├── fix_hub.py
│   ├── fix_twilight_java_version.py
│   ├── games_and_plugins_report.json
│   ├── gen_hunterjob_rm.py
│   ├── gen_swordtest_rm.py
│   ├── github_radar.py
│   ├── main.py
│   ├── multi_radar.py
│   ├── pitch_gen.py
│   ├── push_all_readmes.py
│   ├── push_big.log
│   ├── push_big_readmes.py
│   ├── push_readmes.log
│   ├── run_twilight_build.py
│   ├── setup_twilight_bundle.py
│   └── ui_html.py
├── _link_repo/
│   └── url.txt
├── ai_helper/
│   └── static_web_runner.py
├── config/
├── core/
│   ├── active_project.txt
│   ├── autopilot.log
│   ├── autopilot.py
│   ├── code_indexer.py
│   ├── core_sandbox.py
│   ├── crash_log.txt
│   ├── engine.py
│   ├── executor.py
│   ├── factory_kernel.py
│   ├── file_ops.py
│   ├── iphone_link.txt
│   ├── mobile_url.txt
│   ├── parser.py
│   ├── patch_guard.py
│   ├── plugin_bus.py
│   ├── response_guard.py
│   ├── run.log
│   ├── task_queue.py
│   ├── task_sanitizer.py
│   ├── task_watcher.py
│   ├── text_codec.py
│   ├── validator.py
│   ├── watcher.log
│   ├── watcher_config.json
│   └── watcher_status.json
├── frontend/
│   └── app.js
├── guards/
│   ├── boot_crash.log
│   ├── crash_guard.py
│   ├── crash_log.txt
│   ├── iron_shield.py
│   ├── module_isolator.py
│   ├── nudge_guard.py
│   ├── recovery_guard.py
│   ├── run.log
│   ├── safe_boot.py
│   └── session_pin.txt
├── hub/
├── locales/
│   ├── en.json
│   ├── es.json
│   ├── pt.json
│   └── ru.json
├── plugins/
│   └── system_health.py
├── scripts/
│   └── hover_link_hook.py
├── stress_test/
│   └── big_module.py
├── tests/
│   ├── conftest.py
│   └── test_integrity.py
├── userscript/
│   └── ai_helper_bridge.user.js
├── active_project.txt
├── api_actions.py
├── auto_start.vbs
├── autopilot.log
├── boot_crash.log
├── bridge.log
├── crash_log.txt
├── debug_dump.txt
├── departments.json
├── desktop_hub.py
├── detailed_logger.py
├── device_lock.txt
├── devtunnel.exe
├── git_export.py
├── github_whitelist.json
├── github_whitelist.py
├── hub_actions.py
├── hub_builders.py
├── hub_core.py
├── hub_runners.py
├── hub_services.py
├── hub_ui.py
├── hub_views.py
├── i18n.py
├── install_and_run.bat
├── iphone_link.txt
├── jar_builder.py
├── jar_builder_cfg.json
├── mobile_url.txt
├── net_beacon.py
├── panel_ui.py
├── paths.py
├── PROJECT_GUIDE.json
├── README.md
├── README.ru.md
├── remote_bridge.py
├── remote_screen.py
├── requirements.txt
├── run.log
├── run_factory.bat
├── session_pin.txt
├── sitecustomize.py
├── Start_AI_Control_Center.bat
├── start_worker.bat
├── static_web_runner.py
├── strict_project.lock
├── token_report.py
├── token_tracker.py
├── token_usage.jsonl
├── tracker_excel.py
├── tunnel.log
├── tunnel_err.log
├── twilight_templates.py
├── watcher.log
├── watcher_config.json
├── watcher_status.json
└── worker_chat_rotator.py
```
