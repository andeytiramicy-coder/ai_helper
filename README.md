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
