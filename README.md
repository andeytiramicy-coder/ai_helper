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
