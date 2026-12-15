🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)

# 🤖 AI Code Factory & Control Center (`ai_helper`)

![Python](https://shields.io)
![FastAPI](https://shields.io)
![AST Validation](https://shields.io)
![GitHub AutoPush](https://shields.io)

An autonomous multi-project development orchestrator and CI/CD pipeline built with **Python**. Engineered to automate the entire software delivery lifecycle across local repositories: from task queuing and modular code generation to AST syntax validation, artifact packaging, mobile remote control, and automated GitHub deployment.

---

### ✨ Key Capabilities

* **🏭 Autonomous Task Pipeline (`autopilot.py` + `factory_kernel.py`):**
  * Transactional file-operation protocol (`READ`, `CREATE`, `PATCH`, `REPLACE_ALL`, `APPEND`) with chunked output protection.
  * Automatic multi-project routing, context indexing, and integrity checks.
* **🛡 AST Syntax Guard & Self-Healing (`validator.py` + `recovery_guard.py`):**
  * Static Python syntax verification via Abstract Syntax Trees (`ast`) before committing changes to disk.
  * Automatic rollback via `.backups/` on errors and watchdog recovery for stalled tasks.
* **🖥 Desktop Control Center (`desktop_hub.py` + `hub_ui.py`):**
  * Unified dashboard managing Python, TypeScript/FastAPI, Java/Gradle, and Godot workspaces.
  * Real-time queue telemetry, integrated terminal, and Excel reporting (`tracker_excel.py`).
* **📱 Mobile Bridge & Live Screen Control (`remote_bridge.py` + `remote_screen.py`):**
  * PIN-protected mobile web studio and live desktop streaming to monitor builds and queue tasks from a smartphone.
* **🚀 Automated GitHub CI/CD (`git_export.py`):**
  * Zero-click repository initialization, `.gitignore` management, commits, metadata sync, and GitHub push.

---

### ⚡ Quick Start

1. **Clone the repository and create a virtual environment:**
   git clone https://github.com
   cd ai_helper
   python -m venv .venv
   .venv\Scripts\activate

2. **Install dependencies:**
   pip install fastapi uvicorn playwright openpyxl requests

3. **Launch AI Control Center:**
   python desktop_hub.py

---

### 👤 Author

* **Developer:** Ivan ([https://github.com](https://github.com))
* **Telegram:** [@aoriastra](https://t.me)

## 📂 Архитектура проекта

```text
ai_helper/
├── _archive/
├── _link_repo/
│   └── url.txt
├── plugins/
│   └── system_health.py
├── src/
│   └── main/
│       └── java/
│           └── ru/
│               └── twilightfox/
│                   └── brewery/
├── stress_test/
│   └── big_module.py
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
├── launcher_ui.py
├── mobile_url.txt
├── net_beacon.py
├── nudge_guard.py
├── panel_ui.py
├── README.md
├── recovery_guard.py
├── remote_bridge.py
├── remote_screen.py
├── run.log
├── run_factory.bat
├── run_twilight_build.py
├── safe_boot.py
├── server_backend.py
├── session_pin.txt
├── setup_twilight_bundle.py
├── Start_AI_Control_Center.bat
├── strict_project.lock
├── task_queue.py
├── task_watcher.py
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
