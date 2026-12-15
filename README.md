# Minecraft PaperMC Dev Server Launcher

Автономная десктопная утилита для быстрого запуска локального тестового сервера **Minecraft (PaperMC 1.21+)** и проверки плагинов в отдельном окне без привязки к AI Control Center.

## Возможности
- **Автозагрузка ядра:** при первом запуске автоматически скачивает актуальный билд PaperMC 1.21+, принимает EULA и настраивает `server.properties` (`online-mode=false`, плоский мир, творческий режим).
- **Быстрое добавление плагинов:** кнопка выбора `.jar`-файлов с диска или синхронизация в один клик из `C:\Projects\ready_plugins`.
- **Живая консоль:** вывод логов сервера в реальном времени и отправка команд (`op`, `reload`, `iareload`, `stop`).

## Запуск
Запустите двойным кликом файл **`Start_MC_Server.bat`** (или `python launcher_ui.py`).
Подключение из клиента Minecraft: **`localhost`** (`127.0.0.1:25565`).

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
│       ├── java/
│       │   └── ru/
│       │       └── twilightfox/
│       │           ├── brewery/
│       │           └── engine/
│       │               ├── Engine.java
│       │               ├── EntityFactoryAPI.java
│       │               ├── ItemAndGuiAPI.java
│       │               ├── ModelEngineAPI.java
│       │               ├── PhysicsActionAPI.java
│       │               └── WorldBuilderAPI.java
│       └── resources/
│           └── plugin.yml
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
├── build.gradle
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
├── recovery_guard.py
├── remote_bridge.py
├── remote_screen.py
├── run.log
├── run_factory.bat
├── run_twilight_build.py
├── safe_boot.py
├── session_pin.txt
├── settings.gradle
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
