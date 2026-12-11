# 🏭 AI Code Factory & Task Watcher

Автономный модульный оркестратор разработки и CI/CD-конвейер на **Python**, предназначенный для автоматизации полного цикла работы над проектами: от постановки задачи и генерации кода до валидации синтаксиса, автонастройки окружения, тестирования и автодеплоя в GitHub.

---

## 🚀 Ключевые возможности

* **Мультипроектная маршрутизация:** Автоматическое определение целевого репозитория по тексту задачи (`_resolve_target_project`), изоляция контекста и генерация актуальной карты файлов (`PROJECT_CONTEXT.txt`).
* **Безопасная модификация кода:** Поддержка атомарных операций (`CREATE`, `REPLACE_ALL`, `PATCH`, `APPEND`, `READ`), автоматическое резервное копирование изменяемых файлов в `.backups/` и проверка синтаксиса через модуль **`ast`** до записи на диск.
* **Фоновый мониторинг и Autoconfigure (`Task Watcher`):** Непрерывный аудит проектов по декларативному конфигу `watcher_config.json` — автоматическое развёртывание `.env`, инициализация Git, установка зависимостей из `requirements.txt`, проверка AST-синтаксиса всех `.py`-модулей и запуск smoke-тестов.
* **Отказоустойчивость (Self-Healing):** Контроль зависаний и некорректных ответов (`recovery_guard.py`, `nudge_guard.py`) с мягким сбросом таймеров при простое и автоматическим перезапуском шагов.
* **Удалённое управление с мобильных устройств:** Встроенный многопоточный HTTP-сервер (`autopilot.py`), мобильная PWA-панель управления (`panel_ui.py`), трансляция экрана ПК в реальном времени (`remote_screen.py`) и защищённый доступ по PIN/токену (`remote_bridge.py`).
* **Автоматический Git-пайплайн:** Автоматический коммит изменений после каждой успешно выполненной задачи, возможность отката (`git reset --hard`) в один клик и массовый пуш репозиториев на GitHub (`git_export.py`).

---

## 🧩 Архитектура модулей

| Модуль | Назначение |
| :--- | :--- |
| `autopilot.py` | Точка входа, многопоточный HTTP-сервер (`ThreadingHTTPServer`), маршрутизация REST API и запуск фоновых потоков. |
| `engine.py` | Ядро оркестратора: управление очередью задач (`tasks.txt`), формирование промптов с контекстом проекта, парсинг команд и контроль состояний. |
| `task_watcher.py` | Фоновый наблюдатель и модуль автоконфигурации (`autoconfigure`), AST-аудит кодовой базы и запуск smoke-проверок. |
| `watcher_config.json` | Декларативная конфигурация отслеживаемых проектов, правил автонастройки окружения и таймаутов проверок. |
| `file_ops.py` | Файловые операции с резервным копированием, применение дифф-патчей (`PATCH`), определение стека проекта и сборка `PROJECT_CONTEXT.txt`. |
| `validator.py` | Очистка markdown-обёрток и статическая валидация синтаксиса сгенерированного кода. |
| `recovery_guard.py` / `nudge_guard.py` | Модули контроля таймаутов, детекции оборванных команд и восстановления цикла при длительном простое. |
| `api_actions.py` | Обработчик POST-запросов веб-панели (управление очередью, рестарт ядра, Git-операции, вызов ИИ-менеджера). |
| `panel_ui.py` / `remote_screen.py` | Веб-интерфейс управления фабрикой кода и стриминг экрана рабочего стола для работы с телефона. |
| `browser_driver.py` | Нативная автоматизация интерфейса Windows через `Win32 API` (`ctypes`). |
| `git_export.py` | Автоматизация `git add / commit / push` и упаковка проектов в ZIP-архивы. |

---

## ⚙️ Как работает конвейер (Pipeline)

```text
[Постановка задачи (Веб-панель / Телефон / tasks.txt)]
                        │
                        ▼
      [Определение целевого проекта и стека]
                        │
                        ▼
   [Генерация команды: READ / CREATE / PATCH / REPLACE_ALL]
                        │
                        ▼
      [AST-валидация синтаксиса + Бэкап в .backups/]
                        │
                        ▼
 [Task Watcher: проверка .env, pip, AST и smoke-тестов]
                        │
                        ▼
        [Автокоммит и Push в GitHub (main)]
```

---

## 🛠 Быстрый старт

1. **Запуск оркестратора и веб-панели:**
   ```bash
   python autopilot.py
   ```
   После запуска панель управления доступна локально по адресу `http://localhost:8765/panel`, а статус фонового мониторинга — по эндпоинту `http://localhost:8765/api/watcher`.

2. **Разовый аудит всех проектов по конфигу:**
   ```bash
   python task_watcher.py --once
   ```

---

## 📦 Стек технологий

* **Язык:** Python 3.12+ (стандартная библиотека: `asyncio`, `threading`, `http.server`, `ast`, `subprocess`, `ctypes`, `pathlib`, `re`, `json`)
* **Автоматизация и сеть:** `httpx`, `aiohttp`, `Playwright`, `BeautifulSoup4`, `Win32 API`
* **Frontend панели:** Vanilla JavaScript (ES6+), HTML5, CSS3 (PWA)
* **VCS / CI:** Git, GitHub

## 📂 Архитектура проекта

```text
ai_helper/
├── _archive/
│   ├── ai_client.py
│   ├── assistant.py
│   ├── auto_bot.py
│   ├── bot_actions.py
│   ├── bridge.py
│   ├── clipboard_utils.py
│   ├── config.json
│   ├── config_manager.py
│   ├── main.py
│   └── scanner.py
├── _link_repo/
│   └── url.txt
├── src/
│   └── main/
│       └── java/
│           └── ru/
│               └── twilightfox/
│                   └── brewery/
│                       └── CauldronStirManager.java
├── active_project.txt
├── api_actions.py
├── auto_start.vbs
├── autopilot.py
├── beacon_url.txt
├── bridge.log
├── browser_driver.py
├── crash_log.txt
├── desktop_hub.py
├── device_lock.txt
├── devtunnel.exe
├── engine.py
├── file_ops.py
├── git_export.py
├── hub_runners.py
├── hub_ui.py
├── iphone_link.txt
├── jar_builder.py
├── jar_builder_cfg.json
├── kvdb_bucket.txt
├── mini_control.py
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
├── seo_audit.py
├── session_pin.txt
├── Start_AI_Control_Center.bat
├── strict_project.lock
├── task_watcher.py
├── tracker_excel.py
├── tunnel.log
├── tunnel.pid
├── tunnel_err.log
├── validator.py
├── watcher_config.json
└── watcher_status.json
```
