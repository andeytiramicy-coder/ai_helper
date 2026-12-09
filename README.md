# 🏭 AI Code Factory (`ai_helper`)

Локальный конвейер автоматизированной разработки и мобильная веб-студия на Python для управления проектами, генерации кода через ИИ, контроля версий Git, автозаполнения метаданных GitHub и удалённого доступа к экрану ПК со смартфона.

---

## ✨ Основные возможности

- **Автопилот разработки (`engine.py`)** — автоматическое выполнение очереди задач (`tasks.txt`), приём новых задач напрямую из чата (`=== ADD_TASKS: tasks.txt ===`), умное автопереключение между проектами в `C:\Projects`, валидация синтаксиса Python перед записью и резервное копирование (`.backups/`).
- **Мобильная веб-панель (`panel_ui.py` / `autopilot.py`)** — управление проектами, очередью задач, просмотр логов и ручное редактирование кода с любого устройства по адресу `http://localhost:8765/panel`.
- **Удалённый экран ПК (`remote_screen.py`)** — трансляция рабочего стола в HD/Эконом режиме (`/screen`), поддержка мультитач-зума, кликов ЛКМ/ПКМ/2x, горячих клавиш и ввода текста со смартфона.
- **Безопасная привязка устройства (`remote_bridge.py`)** — защита доступа по PIN-коду с привязкой токена конкретного смартфона (`device_lock.txt`).
- **ИИ-Менеджер клиентов** — генерация структурированных откликов на ТЗ, уточняющих вопросов и разбивка требований на готовые задачи для очереди.
- **Автоматизация Git и GitHub (`git_export.py`)** — автокоммиты, `git pull --rebase` и немедленный `git push` после каждой задачи, автообновление описания и тегов репозитория через GitHub CLI (`gh repo edit`), массовая синхронизация («Закоммитить ВСЁ») и сборка ZIP-архивов.
- **Мини-окно управления (`mini_control.py`)** — компактный поверх-всех-окон виджет (Tkinter) для быстрой паузы/запуска конвейера и перехода в веб-студию.

---

## 🏗 Архитектура и структура файлов

```text
ai_helper/
├── autopilot.py        # HTTP-сервер (порт 8765), маршрутизация GET/POST и CORS
├── api_actions.py      # Обработчик REST API команд панели (/api/pause, /api/git_push_all и др.)
├── engine.py           # Ядро конвейера: парсинг протокола ИИ, очередь задач, автопуш
├── file_ops.py         # Работа с файлами, бэкапы, патчинг (PATCH), экспорт PROJECT_CONTEXT.txt
├── validator.py        # Очистка Markdown и проверка синтаксиса Python (ast.parse)
├── git_export.py       # Инициализация Git, автонастройка .gitignore, push, gh repo edit и ZIP
├── panel_ui.py         # HTML/CSS/JS интерфейс мобильной веб-студии
├── remote_screen.py    # Стриминг экрана ПК (PIL ImageGrab) и эмуляция ввода WinAPI
├── remote_bridge.py    # Авторизация и привязка мобильного устройства по PIN
├── mini_control.py     # Плавающий виджет управления статусом конвейера на рабочем столе
├── browser_driver.py   # Низкоуровневая автоматизация буфера обмена и окна браузера (WinAPI)
├── run_factory.bat     # Скрипт запуска сервера с автоперезапуском (код выхода 42)
├── auto_start.vbs      # Фоновый автозапуск студии, VS Code и браузера при старте Windows
└── _archive/           # Ранние прототипы и утилиты (Ollama, Flask, Tkinter GUI)
```

---

## ⚙️ Требования и запуск

- **ОС:** Windows 10 / 11
- **Python:** 3.10+ (`pip install pillow`)
- **Опционально:** GitHub CLI (`gh`) для автоматического заполнения описания и тегов репозиториев.

Запуск студии:
```bat
run_factory.bat
```
Веб-панель доступна по адресу: `http://localhost:8765/panel`.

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
├── active_project.txt
├── api_actions.py
├── auto_start.vbs
├── autopilot.py
├── beacon_url.txt
├── browser_driver.py
├── crash_log.txt
├── device_lock.txt
├── devtunnel.exe
├── engine.py
├── file_ops.py
├── git_export.py
├── iphone_link.txt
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
├── run_factory.bat
├── seo_audit.py
├── session_pin.txt
├── task_watcher.py
├── tunnel.log
├── tunnel.pid
├── tunnel_err.log
├── validator.py
└── watcher_config.json
```
