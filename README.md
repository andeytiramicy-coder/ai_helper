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
