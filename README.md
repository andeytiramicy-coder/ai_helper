# TwilightCoreEngine

Высокоуровневый SDK и 3D/Action-движок поверх **PaperMC 1.21+ (Java 21+)** для быстрой разработки игровых механик, кастомных 3D-моделей, боссов, физики и арен без рутинного бойлерплейта.

## Архитектура SDK
- `Engine.models()` (`ModelEngineAPI`) — координатные 3D-риги на `ItemDisplay`, кривые Безье и плавная интерполяция костей.
- `Engine.entities()` (`EntityFactoryAPI`) — Fluent-конструктор боссов и кастомных мобов с привязкой 3D-моделей и ИИ.
- `Engine.physics()` (`PhysicsActionAPI`) — векторные рывки (Dash + i-frames), отбрасывание, притягивание, сферические хитбоксы, RayTrace и бег по стенам.
- `Engine.world()` (`WorldBuilderAPI`) — процедурная генерация арен, платформ, колец частиц и триггер-зон.
- `Engine.items()` / `Engine.ui()` (`ItemAndGuiAPI`) — регистрация предметов с `CustomModelData` и сборка инвентарных GUI-меню.

## Проверка в игре
После установки `TwilightCoreEngine.jar` в `plugins/` выполните команду **`/tengine demo`** для мгновенного построения тестовой арены и спавна анимированного 3D-рига. Полный справочник методов для генерации модулей находится в **`ENGINE_SDK.md`**.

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
├── ENGINE_SDK.md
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
