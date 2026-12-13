# 🤖 AI Code Factory & Control Center (`ai_helper`)

![Python](https://shields.io)
![FastAPI](https://shields.io)
![AST Validation](https://shields.io)
![GitHub AutoPush](https://shields.io)

Автономный мультипроектный оркестратор разработки и CI/CD-конвейер на **Python**, предназначенный для полного цикла работы над репозиториями: от постановки задач и генерации модульного кода до синтаксической AST-валидации, сборки JAR/архивов, удалённого управления со смартфона и автоматического пуша в GitHub.

---

### ✨ Ключевые возможности

* **🏭 Автономный конвейер задач (`autopilot.py` + `factory_kernel.py`):**
  * Поддержка протокола безопасных файловых операций (`READ`, `CREATE`, `PATCH`, `REPLACE_ALL`, `APPEND`) с защитой от обрыва вывода.
  * Автоматическая разбивка крупных модулей и контроль целостности изменений.
* **🛡 Встроенный AST-валидатор и защита от сбоев (`validator.py` + `recovery_guard.py`):**
  * Проверка синтаксиса Python через абстрактное синтаксическое дерево (`ast`) до сохранения файла на диск.
  * Автоматический откат при повреждении критических модулей и самовосстановление фоновых воркеров.
* **🖥 Десктопный центр управления (`desktop_hub.py` + `hub_ui.py`):**
  * Единое окно управления всеми локальными проектами (Python, TypeScript/FastAPI, Java/Gradle, Godot).
  * Живой мониторинг очереди задач, логов выполнения и экспорт отчётов в Excel (`tracker_excel.py`).
* **📱 Мобильный мост и трансляция экрана (`remote_bridge.py` + `remote_screen.py`):**
  * Веб-интерфейс и HTTP-туннель для контроля прогресса, запуска сборки и отправки новых задач напрямую со смартфона.
* **🚀 Интеграция с GitHub (`git_export.py`):**
  * Автоматическая инициализация репозиториев, генерация `.gitignore`, коммиты и публикация в GitHub.

---

### 🏗 Структура проекта

* `desktop_hub.py` / `hub_ui.py` / `hub_views.py` — графический центр управления проектами, очередями и сервисами.
* `autopilot.py` / `engine.py` / `browser_driver.py` — движок выполнения команд ИИ-агента и взаимодействия с веб-интерфейсом LLM.
* `file_ops.py` / `validator.py` / `recovery_guard.py` — транзакционная запись файлов, AST-проверка и резервное восстановление.
* `remote_bridge.py` / `remote_screen.py` — сервер удалённого доступа и стриминга состояния.
* `jar_builder.py` / `git_export.py` — автоматическая сборка плагинов/архивов и синхронизация с GitHub.

---

### ⚡ Быстрый старт

1. **Клонируйте репозиторий и создайте виртуальное окружение:**
   git clone https://github.com
   cd ai_helper
   python -m venv .venv
   .venv\Scripts\activate

2. **Установите зависимости:**
   pip install fastapi uvicorn playwright openpyxl requests

3. **Запустите AI Control Center:**
   python desktop_hub.py

---

### 👤 Автор

* **Разработчик:** Иван ([https://github.com](https://github.com))
* **Telegram для связи:** [@aoriastra](https://t.me)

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
├── crash_log.txt
├── desktop_hub.py
├── device_lock.txt
├── devtunnel.exe
├── engine.py
├── factory_kernel.py
├── file_ops.py
├── fix_hub.py
├── git_export.py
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
├── recovery_guard.py
├── remote_bridge.py
├── remote_screen.py
├── run.log
├── run_factory.bat
├── safe_boot.py
├── session_pin.txt
├── Start_AI_Control_Center.bat
├── strict_project.lock
├── task_queue.py
├── task_watcher.py
├── tracker_excel.py
├── tunnel.log
├── tunnel.pid
├── tunnel_err.log
├── validator.py
├── watcher.log
├── watcher_config.json
└── watcher_status.json
```
