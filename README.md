# AI Control Center (`ai_helper`)

🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)

Autonomous AI Code Factory and Desktop Control Center for multi-project task orchestration, AST-validated code generation, PaperMC plugin builds, and mobile remote control.

## 🚀 Key Features
- **Multi-Project Queue Orchestrator (`engine.py`, `task_queue.py`)** — automatic project switching, structured command parsing (`CREATE`, `PATCH`, `REPLACE_ALL`, `APPEND`), truncation recovery, and automated retries.
- **Desktop Control Center (`desktop_hub.py`, `hub_ui.py`, `hub_views.py`)** — `Tkinter`-based management GUI for core services, live log streaming, GitHub whitelist controls, and an embedded PowerShell terminal.
- **Code Quality & AST Validation (`task_watcher.py`, `validator.py`)** — background Python syntax verification via `ast`, automated `.env` and dependency setup, and smoke test execution.
- **SQLite & Excel Task Tracking (`tracker_excel.py`)** — real-time task history synchronization into `tracker.db` and formatted multi-sheet `PROJECT_TRACKER.xlsx` reports.
- **Mobile Studio & Remote Screen (`autopilot.py`, `panel_ui.py`, `remote_screen.py`)** — PIN-protected web dashboard, real-time desktop screen streaming, and remote queue control via DevTunnels.
- **PaperMC Plugin Builder (`jar_builder.py`, `setup_twilight_bundle.py`)** — automated Gradle/Maven `.jar` compilation and local test server deployment.

## 🛠 Quick Start
Launch the full desktop control center:
```bash
python desktop_hub.py
```
Or run the standalone HTTP autopilot server and web dashboard on port `8765`:
```bash
python autopilot.py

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
├── _sync_gh_descriptions.py
├── _translate_readmes.py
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
├── fix_hub.py
├── fix_twilight_java_version.py
├── games_and_plugins_report.json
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
