# ⚔️ Swordtest — 3D Melee Combat & Physics Action Prototype

[![Godot Engine](https://shields.io)](https://godotengine.org)
[![GDScript](https://shields.io)](https://godotengine.org)
[![Architecture](https://shields.io)](#architecture)
[![Genre](https://shields.io)](#combat-system)

🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)

A physics-driven **3D melee combat prototype** built in **Godot 4** and **GDScript**, engineered around responsive directional swordplay, stamina-based movement, finite state machines (FSM), and modular 3D scene architecture.

---

## 🎯 Overview

**Swordtest** serves as an extensible action-combat sandbox and technical showcase for third-person 3D melee mechanics in Godot 4. Rather than relying on monolithic player scripts, the codebase is cleanly decoupled across **72 typed GDScript modules**, separating input buffering, animation state machines, weapon hitbox sweeps, camera rig smoothing, and enemy AI behaviors.

---

## ⚔️ Combat System & Gameplay Mechanics

- **Directional Sword Combat & Combo Chains** — multi-stage light and heavy attack sequences with frame-accurate active hitbox windows, input buffering, and combo cancel transitions.
- **Physics-Driven Hit Detection** — continuous raycast/shape-sweep weapon blade checks (`Area3D` / `ShapeCast3D`) ensuring reliable collision registration even during high-velocity swings.
- **Defensive Mechanics & Stamina Economy** — timed parries, directional dodge rolls with invulnerability frames (`i-frames`), posture/stamina regeneration curves, and hit-stop feedback.
- **Third-Person Camera & Lock-On Rig** — smooth spring-arm camera tracking with soft/hard target lock-on, strafing orientation, and dynamic field-of-view adjustments.
- **Modular Enemy AI** — state-driven enemy controllers capable of spacing, telegraphing attacks, reacting to stagger/knockback impulses, and executing counter-combos.

---

## 🏗️ Architecture (72 GDScript Modules)

The project follows strict separation of concerns using Godot 4 composition patterns (`Node3D` components, signals, and typed `Resource` configs):

| Layer | Responsibility | Key Components |
| :--- | :--- | :--- |
| **Core & Entry** | Scene lifecycle, global combat signals, arena initialization | `game_manager.tscn`, game loop & state coordinators |
| **Player Controller** | Locomotion, gravity/air control, dodge rolls, stamina pool | Movement state nodes, input buffer handlers |
| **Combat & Hitboxes** | Combo trees, damage calculation, knockback & hit-stop | Weapon blade sweepers, hurtbox receivers |
| **Camera Rig** | Spring-arm collision avoidance, target lock-on interpolation | Third-person camera controller |
| **Enemy AI** | Aggro detection, attack telegraphing, combat state transitions | AI behavior state machines |
| **UI & Telemetry** | Health/stamina bars, lock-on reticles, debug state overlays | HUD controllers |

---

## 🎮 Default Controls

| Action | Keyboard & Mouse |
| :--- | :--- |
| **Move** | `W` `A` `S` `D` |
| **Camera Look** | `Mouse Move` |
| **Light Attack / Combo** | `Left Mouse Button (LMB)` |
| **Heavy Attack / Parry** | `Right Mouse Button (RMB)` |
| **Dodge Roll / Dash** | `Space` |
| **Sprint** | `Shift` |
| **Target Lock-On** | `Middle Mouse Button (MMB)` / `Tab` |

---

## 🚀 Getting Started

### Prerequisites
- **Godot Engine 4.3+** (Standard or .NET build)
- GPU supporting Vulkan (`Forward+` or `Mobile` renderer)

### Running the Project
1. Clone the repository:
   ```bash
   git clone https://github.com
   ```
2. Open **Godot 4**, click **Import**, and select `project.godot` inside the `Swordtest` directory.
3. Press **`F5`** (or click **Run Project**) to launch the main combat arena (`res://game_manager.tscn`).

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
├── _fix_hunterjob_db.py
├── _fix_hunterjob_parsers.py
├── _inspect_hunterjob.py
├── _sync_gh_descriptions.py
├── _translate_readmes.py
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
