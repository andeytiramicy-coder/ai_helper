

https://github.com/user-attachments/assets/ab39ce2d-9e96-456a-8259-c38dfed9c736

# 🤖 My Bot — Asynchronous Telegram AI Assistant & Channel Monitor

[![Python](https://shields.io)](https://python.org)
[![aiogram](https://shields.io)](https://aiogram.dev)
[![SQLite](https://shields.io)](https://sqlite.org)
[![Asyncio](https://shields.io)](https://python.org)

🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)

An asynchronous **Telegram AI assistant bot** engineered with **Python** and **aiogram 3**, featuring persistent per-user conversation memory in **SQLite**, automated background channel monitoring, and modular LLM API integration.

---

## 🚀 Key Features

- **Fully Asynchronous Core (`aiogram 3`)** — non-blocking event loop handling text messages, slash commands, callback queries, and inline keyboards with low latency.
- **Persistent Conversation Memory (`SQLite`)** — stores multi-turn dialogue history per user/chat, enabling context-aware LLM responses with one-click history reset commands.
- **Automated Channel Monitoring** — background `asyncio` workers track target Telegram channels, filter posts by custom keyword rules, and deliver real-time digests.
- **Pluggable AI Backend** — clean adapter layer supporting local (Ollama) and cloud OpenAI-compatible LLM endpoints via environment configuration.
- **Resilient Error Handling** — structured logging, graceful shutdown hooks, and automatic rate-limit backoff for Telegram Bot API requests.

---

## 🏗️ Architecture

| Layer | Responsibility |
| :--- | :--- |
| **Bot Entry & Dispatcher** | Initializes `Bot` & `Dispatcher`, registers routers/middlewares, and manages background polling tasks |
| **Handlers & Routers** | Processes user commands (`/start`, `/clear`, `/help`), inline menus, and conversational AI prompts |
| **Storage Layer (`SQLite`)** | Manages chat history tables, user preferences, and channel subscription state |
| **Channel Watcher Worker** | Asynchronous background loop polling subscribed channels and dispatching filtered alerts |
| **AI Service Client** | Formats system/user message windows and communicates with external or local LLM APIs |

---

## 🛠️ Quick Start

### 1. Clone & Install Dependencies
```bash
git clone https://github.com
cd my_bot
pip install -r requirements.txt
```

### 2. Configure Environment
Create a `.env` file in the project root:
```env
BOT_TOKEN=your_telegram_bot_token
AI_API_URL=http://localhost:11434/v1/chat/completions
AI_API_KEY=optional_api_key
AI_MODEL=llama3
```

### 3. Run the Bot
```bash
python bot.py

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
├── _apply_all_12_repos.py
├── _fix_hunterjob_db.py
├── _fix_hunterjob_parsers.py
├── _inspect_hunterjob.py
├── _meta_p1.py
├── _meta_p2.py
├── _repo_meta_12.py
├── _run_sync_2.py
├── _run_sync_now.py
├── _sync_gh_descriptions.py
├── _translate_readmes.py
├── _write_swordtest_readme.py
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
