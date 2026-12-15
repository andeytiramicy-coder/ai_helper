from pathlib import Path

F = chr(96) * 3
ROOT = Path(r"C:\Projects\chaosvale")

def build_tree(base: Path) -> str:
    ignore = {".git", ".godot", ".import", "__pycache__", ".vscode", ".idea"}
    if not base.exists():
        return (
            "chaosvale/\n"
            "├── project.godot\n"
            "├── icon.svg\n"
            "├── scenes/\n"
            "│   ├── main.tscn\n"
            "│   ├── hero/hero_commander.tscn\n"
            "│   └── units/squad_unit.tscn\n"
            "└── scripts/\n"
            "    ├── core/game_manager.gd\n"
            "    ├── camera/hybrid_camera.gd\n"
            "    ├── combat/hero_combat.gd\n"
            "    ├── rts/squad_controller.gd\n"
            "    └── world/faction_ai.gd"
        )
    lines = ["chaosvale/"]
    def walk(directory: Path, prefix: str = ""):
        entries = sorted(
            [p for p in directory.iterdir() if p.name not in ignore and not p.name.endswith(".uid")],
            key=lambda p: (p.is_file(), p.name.lower()),
        )
        for idx, entry in enumerate(entries):
            is_last = idx == len(entries) - 1
            connector = "└── " if is_last else "├── "
            lines.append(f"{prefix}{connector}{entry.name}{'/' if entry.is_dir() else ''}")
            if entry.is_dir():
                walk(entry, prefix + ("    " if is_last else "│   "))
    walk(base)
    return "\n".join(lines)

TREE_BLOCK = build_tree(ROOT)

CONTENT = f"""# Chaosvale — Hybrid 3D Sandbox Action-RPG & RTS

![Godot Engine](https://shields.io)
![GDScript](https://shields.io)
![Modules](https://shields.io)
![Genre](https://shields.io)

> **Seamless 67-module hybrid 3D Sandbox Action-RPG and Real-Time Strategy (RTS) engine built on Godot 4.** Transition instantaneously between third-person hero hack-and-slash combat and a top-down tactical command view to direct squads, manage settlement economies, and wage dynamic multi-faction warfare.

---

## Key Features

- **Dual-Perspective Camera & Control Switching:** Toggles smoothly between an over-the-shoulder third-person Action-RPG spring-arm rig and an elevated isometric/top-down RTS tactical camera with edge-panning, zoom bounds, and free-look rotation.
- **Third-Person Hero Combat Engine:** Equips the player commander with directional melee combos, stamina-gated dodge rolls, blocking/parrying, ranged abilities, and hitbox/hurtbox damage resolution on the battlefield.
- **Squad Selection & Tactical Formations:** Supports marquee box-selection, control groups (`Ctrl + 1..9`), waypoint queuing, stance toggles (`Aggressive`, `Defensive`, `Hold`), and dynamic formation offsets (line, wedge, shield-wall).
- **Resource Economy & Settlement Construction:** Simulates multi-resource gathering (Gold, Timber, Stone, Iron, Food), worker task assignment, building placement previews with NavMesh obstacle carving, and unit recruitment queues.
- **Autonomous AI Factions & World Simulation:** Drives rival AI kingdoms across strategic macro-cycles—evaluating territory threats, expanding outposts, assembling warbands, and launching coordinated raids in real time.
- **67-Module Decoupled Architecture:** Organizes gameplay systems, UI panels, data resources, AI blackboards, and projectile/combat controllers into clean, signal-driven GDScript modules for rapid iteration.

---

## Architecture

| Subsystem / Layer | Core Responsibility | Key Godot Nodes & Patterns |
| :--- | :--- | :--- |
| **Game Loop & Mode Switcher** | Coordinates global state, time-scale, and instant transitions between `HERO_MODE` and `RTS_MODE`. | `Node`, Autoload Event Bus, State Machine |
| **Hybrid Camera Controller** | Interpolates spring-arm pitch/yaw in Action-RPG mode and handles pan/zoom/raycast picking in RTS mode. | `Camera3D`, `SpringArm3D`, Physics RayQuery |
| **Hero Action-RPG Controller** | Executes third-person locomotion, stamina management, melee combo chains, and skill cooldowns. | `CharacterBody3D`, `Area3D` HitBoxes, `AnimationTree` |
| **RTS Selection & Command** | Projects 2D screen-space drag boxes onto 3D world units and dispatches move/attack/gather orders. | `Control` Marquee Overlay, `NavigationAgent3D` |
| **Squad & Formation Manager** | Computes slot coordinates around rally points and coordinates group cohesion during flanking maneuvers. | `Node3D` Squad Anchors, Steering Behaviors |
| **Economy & Base Builder** | Tracks faction stockpiles, validates terrain build grids, constructs structures, and processes unit production. | `Resource` Blueprints, `GridMap` / `StaticBody3D` |
| **Strategic Faction AI** | Evaluates diplomatic hostility, economy budgets, and military strength to schedule raids and expansions. | Utility AI Scorer, Blackboard Data, Timers |
| **Combat & Projectile Pipeline** | Resolves armor mitigation, AoE splash damage, status effects, and pooled ranged projectiles across all actors. | `Area3D`, `RayCast3D`, Custom `DamageInfo` |
| **Tactical HUD & Minimap** | Renders context-sensitive UI: hero vitality/stamina bars in RPG mode; unit cards, build menus, and minimap in RTS mode. | `CanvasLayer`, `SubViewport`, Signal Bindings |

---

## Quick Start

### 1. Prerequisites

- **Godot Engine 4.2+** (Standard GDScript edition with Forward+ or Mobile 3D renderer).
- **Git** (for repository cloning and version tracking).

### 2. Project Setup

1. Open **Godot 4** and click **Import** in the Project Manager.
2. Navigate to `C:\\Projects\\chaosvale\\project.godot` and select **Import & Edit**.
3. Wait for initial asset reimport and class registration across all 67 GDScript modules.

### 3. Controls & Gameplay Loop

Press **F5** to launch the sandbox world. Use the hybrid control scheme below to command your faction and fight alongside your troops:

| Input | Action-RPG Mode (Third-Person) | RTS Command Mode (Tactical View) |
| :--- | :--- | :--- |
| `Tab` / `V` | Switch to RTS Tactical Camera | Switch back to Third-Person Hero Control |
| `W` `A` `S` `D` | Move Hero relative to camera | Pan tactical camera across the terrain |
| `Mouse Move` | Orbit third-person camera | Move cursor / edge-pan at screen borders |
| `Left Click` | Light melee slash / combo attack | Select unit or drag marquee selection box |
| `Right Click` | Guard / Parry / Aim secondary skill | Issue Move, Gather, or Attack-Move order |
| `Space` | Dodge roll / Jump | Center camera on Hero Commander |
| `1` – `5` | Trigger Hero combat abilities | Recall assigned unit control groups (`Ctrl+#` to bind) |
| `B` | Quick-toggle tactical build overlay | Open Settlement Construction & Recruitment menu |

### 4. Extending Modules & Faction Rules

{F}gdscript
# Example: Switching control modes and issuing a squad formation order via the EventBus
func toggle_command_perspective(is_rts_active: bool) -> void:
	EventBus.perspective_changed.emit(is_rts_active)
	if is_rts_active and active_squad != null:
		active_squad.set_formation(SquadFormation.Type.SHIELD_WALL)
{F}

---

## Project Structure

{F}text
{TREE_BLOCK}
{F}

---

## Engineering Conventions

- **Signal-First Communication:** Cross-module interactions across the 67 scripts route through centralized signals rather than hardcoded `get_node()` paths, keeping combat, UI, and AI independent.
- **Physics & Navigation Separation:** High-level faction AI decisions run on staggered intervals to preserve frame budget, while hero combat and `NavigationAgent3D` avoidance run deterministically inside `_physics_process`.
- **Modular Scene Composition:** Every unit, building, and hero archetype inherits a shared health/faction component interface so both player commands and AI scripts interact uniformly with all entities.
"""

target = ROOT / "README.md"
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(CONTENT.strip() + "\n", encoding="utf-8")
lines = target.read_text(encoding="utf-8").splitlines()
print(f"Written {len(lines)} lines to {target}")
