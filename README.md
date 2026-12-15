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
