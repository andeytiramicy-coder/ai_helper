# ⚙️ AI Code Factory — Autonomous Multi-Project Control Center

![Python](https://shields.io) ![AST Validation](https://shields.io) ![FastAPI / HTTP](https://shields.io) ![Automation](https://shields.io)

> 🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)

**AI Code Factory (`ai_helper`)** is a local-first autonomous software engineering platform and multi-project control center built with **Python 3.11+**. It orchestrates multi-step code generation pipelines across heterogeneous workspaces (Python, TypeScript, Java 21, Godot 4), enforces strict **Abstract Syntax Tree (AST)** validation gates before writing files, automates Git synchronization, and exposes a secure remote mobile bridge.

---

## 🚀 Key Features

- **AST Syntax & Integrity Gate (`validator.py` & `task_watcher.py`)**
  - Every generated or patched Python module is parsed and verified via Python's `ast` module before disk commit.
  - Automatic rollback and retry prompts prevent broken syntax or truncated files from ever entering a repository.
- **Autonomous Task Queue & Command Engine (`engine.py` & `task_queue.py`)**
  - Supports structured atomic operations (`READ`, `CREATE`, `PATCH`, `APPEND`, `REPLACE_ALL`) with automatic chunking for large modules.
  - Manages persistent per-project task queues (`tasks.txt`) with failure recovery (`recovery_guard.py`) and idle watchdog nudges (`nudge_guard.py`).
- **Desktop Command Center & Live Telemetry (`desktop_hub.py` & `hub_*.py`)**
  - Modular multi-panel desktop GUI (`hub_ui.py`, `hub_views.py`, `hub_actions.py`, `hub_services.py`) with embedded terminal, live syntax health checks (`plugins/system_health.py`), and Excel/SQLite progress tracking (`tracker_excel.py`).
- **Remote Mobile Studio & Tunnel Bridge (`autopilot.py` & `remote_bridge.py`)**
  - Built-in HTTP control server (port `8765`) paired with remote tunnel support (`net_beacon.py`, `remote_screen.py`) to monitor builds and dispatch tasks from mobile devices.
- **Automated Git & Multi-Language Build Pipelines (`git_export.py` & `jar_builder.py`)**
  - Automatically configures `.gitignore`, updates repository architecture trees, synchronizes GitHub metadata, and compiles multi-module Java 21 PaperMC plugins (`jar_builder.py`).

---

## 🏗 System Architecture

| Layer / Module | Key Files | Responsibility |
| :--- | :--- | :--- |
| **Safe Boot & Kernel** | `safe_boot.py`, `factory_kernel.py`, `recovery_guard.py` | Process bootstrap, crash recovery, lock management, and watchdog supervision |
| **Autopilot & Web Bridge** | `autopilot.py`, `browser_driver.py`, `remote_bridge.py` | HTTP server (port 8765), browser LLM bridge, and remote screen/mobile control |
| **Code Execution Engine** | `engine.py`, `file_ops.py`, `validator.py`, `text_codec.py` | Structured command parser, atomic file patching, encoding normalization, and AST validation |
| **Desktop Control Hub** | `desktop_hub.py`, `hub_core.py`, `hub_ui.py`, `hub_views.py` | Multi-project GUI dashboard, terminal runner (`hub_runners.py`), and Excel/SQLite reporting |
| **Git & Build Automation** | `git_export.py`, `jar_builder.py`, `github_whitelist.py` | Automated Git commits/pushes, ASCII tree generation, and Java 21 JAR compilation |
| **Health & Telemetry** | `task_watcher.py`, `plugins/system_health.py`, `net_beacon.py` | Continuous workspace auditing, syntax verification, and network tunnel monitoring |

---

## 🛠 Quick Start

### 1. Clone & Set Up Environment

```bash
git clone https://github.com
cd ai_helper
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Workspace

Create a `.env` file in the root directory (optional for GitHub and tunnel integrations):

```env
GITHUB_USER=andeytiramicy-coder
AUTOPILOT_PORT=8765
STRICT_AST_CHECK=1
```

### 3. Launch the Control Center

```bash
python safe_boot.py
```

Or launch via the Windows batch entry point:

```bash
Start_AI_Control_Center.bat
```

---

## 📂 Project Structure

```text
ai_helper/
├── plugins/
│   └── system_health.py         # Workspace syntax & health diagnostic plugin
├── autopilot.py                 # HTTP server (port 8765) & browser automation driver
├── browser_driver.py            # Web LLM session & prompt dispatch controller
├── desktop_hub.py               # Main desktop GUI entry point
├── engine.py                    # Core task execution & structured diff parser
├── factory_kernel.py            # Multi-project orchestration kernel
├── file_ops.py                  # Safe atomic file I/O and backup manager
├── git_export.py                # Automated Git sync, .gitignore & GitHub metadata
├── hub_actions.py               # UI event handlers and task queue triggers
├── hub_builders.py              # Build pipeline & project scaffolding helpers
├── hub_core.py                  # Shared state and workspace registry
├── hub_runners.py               # Subprocess & background terminal executors
├── hub_services.py              # Background polling & telemetry services
├── hub_ui.py                    # Layout components and custom widgets
├── hub_views.py                 # Multi-tab project & log views
├── jar_builder.py               # Multi-module Java 21 / PaperMC JAR compiler
├── net_beacon.py                # Remote tunnel & mobile URL broadcaster
├── nudge_guard.py               # Idle-state recovery & continuation guard
├── recovery_guard.py            # Crash detection & state restoration
├── remote_bridge.py             # Remote mobile API & command bridge
├── remote_screen.py             # Live workspace status & screen streamer
├── safe_boot.py                 # Entry point with crash guard & environment check
├── task_queue.py                # Persistent task queue parser (tasks.txt)
├── task_watcher.py              # Continuous AST syntax auditor
├── text_codec.py                # UTF-8 / mojibake normalization utilities
├── tracker_excel.py             # SQLite & Excel (.xlsx) task analytics exporter
└── validator.py                 # AST syntax gate & structural code validator

## 📂 Архитектура проекта

```text
ai_helper/
├── _archive/
├── _link_repo/
│   └── url.txt
├── plugins/
│   └── system_health.py
├── stress_test/
│   └── big_module.py
├── _fix_hunterjob_db.py
├── _fix_hunterjob_parsers.py
├── _inspect_hunterjob.py
├── _readme_p1.py
├── _readme_p2.py
├── _readme_profile.py
├── _sync_gh_descriptions.py
├── _translate_readmes.py
├── _write_builders_readme.py
├── _write_chaosvale_readme.py
├── _write_exchange_readme.py
├── _write_godot_souls_readme.py
├── _write_my_bot_readme.py
├── _write_swordtest_readme.py
├── _write_twilightfox_readme.py
├── _write_verblume_readme.py
├── _write_verblume_v1_readme.py
├── _write_wb_stocks_readme.py
├── active_project.txt
├── api_actions.py
├── auto_start.vbs
├── autopilot.log
├── autopilot.py
├── boot_crash.log
├── bridge.log
├── browser_driver.py
├── check_games.py
├── crash_log.txt
├── desktop_hub.py
├── device_lock.txt
├── devtunnel.exe
├── engine.py
├── factory_kernel.py
├── file_ops.py
├── fix_and_push_all.py
├── fix_hub.py
├── fix_twilight_java_version.py
├── games_and_plugins_report.json
├── gen_hunterjob_rm.py
├── gen_swordtest_rm.py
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
├── iphone_link.txt
├── jar_builder.py
├── jar_builder_cfg.json
├── mobile_url.txt
├── net_beacon.py
├── nudge_guard.py
├── panel_ui.py
├── push_all_readmes.py
├── push_big.log
├── push_big_readmes.py
├── push_readmes.log
├── README.md
├── README.ru.md
├── recovery_guard.py
├── remote_bridge.py
├── remote_screen.py
├── run.log
├── run_factory.bat
├── run_twilight_build.py
├── safe_boot.py
├── session_pin.txt
├── setup_twilight_bundle.py
├── Start_AI_Control_Center.bat
├── strict_project.lock
├── task_queue.py
├── task_watcher.py
├── text_codec.py
├── tracker_excel.py
├── tunnel.log
├── tunnel.pid
├── tunnel_err.log
├── twilight_templates.py
├── validator.py
├── watcher.log
├── watcher_config.json
└── watcher_status.json
```
