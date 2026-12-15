from pathlib import Path

F = chr(96) * 3
ROOT = Path(r"C:\Projects\TwilightFox-Plugins")

def build_tree(base: Path) -> str:
    ignore = {".git", "__pycache__", ".venv", "venv", "target", "build", ".gradle", ".idea", ".vscode"}
    if not base.exists():
        return (
            "TwilightFox-Plugins/\n"
            "├── build_all.py\n"
            "├── TwilightCoreEngine/\n"
            "├── TwilightBreweryAddon/\n"
            "├── TwilightRaces/\n"
            "├── TwilightArtifacts/\n"
            "├── TwilightProfessions/\n"
            "├── TwilightCrafts/\n"
            "├── TwilightShop/\n"
            "├── TwilightHub/\n"
            "├── TwilightEvents/\n"
            "└── TwilightResourceWorld/"
        )
    lines = ["TwilightFox-Plugins/"]
    def walk(directory: Path, prefix: str = "", depth: int = 0):
        if depth > 2:
            return
        entries = sorted(
            [p for p in directory.iterdir() if p.name not in ignore and not p.name.endswith(".class")],
            key=lambda p: (p.is_file(), p.name.lower()),
        )
        for idx, entry in enumerate(entries):
            is_last = idx == len(entries) - 1
            connector = "└── " if is_last else "├── "
            lines.append(f"{prefix}{connector}{entry.name}{'/' if entry.is_dir() else ''}")
            if entry.is_dir():
                walk(entry, prefix + ("    " if is_last else "│   "), depth + 1)
    walk(base)
    return "\n".join(lines)

TREE_BLOCK = build_tree(ROOT)

CONTENT = f"""# TwilightFox-Plugins — Modular 10-Plugin RPG & 3D Action Ecosystem

![Java 21](https://shields.io)
![PaperMC 1.21+](https://shields.io)
![Suite Architecture](https://shields.io)
![Build Automation](https://shields.io)

> **Cohesive, event-driven 10-plugin RPG and 3D action suite engineered for PaperMC 1.21+ on Java 21.** Unifies custom combat physics, playable races, relics, professions, custom crafting, server economies, dynamic world events, and automated resource realms around a central core API and single-command Python build orchestrator.

---

## Key Features

- **Unified Core API & Shared Persistence (`TwilightCoreEngine`):** Centralizes player profiles, custom attribute modifiers, cooldown registries, SQLite/YAML data storage, and cross-plugin event hooks so every module interoperates without tight coupling.
- **Playable Races & Class Passives (`TwilightRaces`):** Provides selectable fantasy lineages with unique active abilities, elemental resistances, movement buffs, and visual particle/model traits.
- **3D Action Combat & Relics (`TwilightArtifacts`):** Implements custom weapons, off-hand artifacts, active skill triggers, custom model data (`CustomModelData`), and projectile/hitbox mechanics built on PaperMC 1.21+ APIs.
- **Deep Progression & Custom Crafting (`TwilightProfessions`, `TwilightCrafts`, `TwilightBreweryAddon`):** Links gathering/crafting skill trees with custom workstation recipes, tiered alchemical brews, and quality-scaled item modifiers.
- **Player Economy, Hub & Dynamic Worlds (`TwilightShop`, `TwilightHub`, `TwilightEvents`, `TwilightResourceWorld`):** Delivers GUI storefronts, lobby selectors, scheduled server-wide boss/invasion events, and auto-resetting resource dimensions.
- **One-Command Multi-Module Build Pipeline (`build_all.py`):** Automates compilation, dependency resolution, shaded JAR packaging, and artifact collection across all 10 plugins in deterministic dependency order.

---

## Plugin Modules Architecture

| # | Plugin Module | Role & Tier | Core Responsibilities & Integrations |
| :--- | :--- | :--- | :--- |
| **01** | `TwilightCoreEngine` | **Core Foundation** | Shared RPG stats, persistent player data manager, PDC (PersistentDataContainer) helpers, custom UI/scoreboard service, and internal event bus. |
| **02** | `TwilightRaces` | **Character Identity** | Race selection GUI, passive attribute scaling, racial active skills, mana/stamina integration, and lore progression milestones. |
| **03** | `TwilightArtifacts` | **Combat & Gear** | Legendary weapons, active/passive relic abilities, 3D custom-modeled gear, elemental damage calculations, and durability/upgrade tiers. |
| **04** | `TwilightProfessions` | **Progression System** | Gathering and crafting XP curves (Mining, Herbalism, Smithing, Alchemy), mastery perks, and level-gated recipe unlocks. |
| **05** | `TwilightCrafts` | **Item Synthesis** | Custom shaped/shapeless/station crafting recipes, multi-ingredient blueprints, quality rolls, and integration with `TwilightProfessions`. |
| **06** | `TwilightBreweryAddon` | **Alchemy & Consumables** | Custom cauldron fermentation, distillation stages, aging barrels, and multi-effect combat/utility potions hooked into core stats. |
| **07** | `TwilightShop` | **Server Economy** | Categorized GUI markets, dynamic supply/demand pricing, NPC merchant bindings, and Vault/internal currency transactions. |
| **08** | `TwilightHub` | **Lobby & Navigation** | Spawn protection, server/realm selector compass menus, cosmetics, parkour checkpoints, and player onboarding flow. |
| **09** | `TwilightEvents` | **World Encounters** | Scheduled world bosses, meteor/rift invasions, dynamic loot tables, contribution leaderboards, and global announcements. |
| **10** | `TwilightResourceWorld` | **Dimension Lifecycle** | Isolated mining/gathering worlds with scheduled terrain regeneration, biome presets, border enforcement, and safe teleportation. |

---

## Build Pipeline (`build_all.py`)

The suite includes a Python build orchestrator (`build_all.py`) that compiles all 10 Java 21 modules in topological dependency order (`TwilightCoreEngine` first, followed by feature and integration plugins) and collects ready-to-deploy `.jar` artifacts.

### Pipeline Stages

1. **Environment & JDK Verification:** Validates that **Java 21** (`javac` / `java -version`) and the configured build tool (Maven / Gradle wrapper) are available on `PATH`.
2. **Core-First Compilation:** Builds `TwilightCoreEngine` and installs/exposes its API artifacts so downstream modules compile against the latest internal signatures.
3. **Parallel / Sequential Module Packaging:** Compiles the remaining 9 plugins, bundles resources (`plugin.yml`, `config.yml`, language files), and verifies manifest versions.
4. **Artifact Collection:** Copies all 10 compiled `.jar` files into a unified output directory (`dist/` or `target/`) for direct drop-in deployment.

### Running the Build

{F}bash
# Build all 10 plugins in dependency order
python build_all.py

# Optional: Clean previous build artifacts before compiling
python build_all.py --clean
{F}

---

## Quick Start

### 1. Server Requirements

- **Server Software:** PaperMC **1.21+** (or Purpur 1.21+ fork).
- **Runtime:** **Java 21** (Eclipse Temurin / Oracle JDK 21).
- **Build Host:** Python **3.10+** (for executing `build_all.py`).

### 2. Compilation & Deployment

{F}bash
# 1. Clone the repository
git clone https://github.com
cd TwilightFox-Plugins

# 2. Compile all 10 plugins via the Python orchestrator
python build_all.py

# 3. Copy all generated JARs into your PaperMC server plugins folder
copy dist\\*.jar C:\\Servers\\Paper121\\plugins\\
{F}

### 3. First Boot & Load Order

1. Start the PaperMC 1.21+ server (`java -Xms4G -Xmx4G -jar paper-1.21.jar nogui`).
2. Verify in console logs that `TwilightCoreEngine` initializes first, followed by the 9 dependent modules without missing-dependency warnings.
3. Configure module-specific settings inside `plugins/Twilight*/config.yml` and reload via `/twilight reload`.

---

## Repository Structure

{F}text
{TREE_BLOCK}
{F}

---

## Development Conventions

- **Java 21 & Modern Paper API:** Use Java 21 records, pattern matching, `PersistentDataContainer`, and Paper Adventure `Component` text formatting instead of legacy string color codes.
- **Core-First Dependency Rule:** Feature plugins (`TwilightRaces`, `TwilightArtifacts`, `TwilightEvents`, etc.) depend on `TwilightCoreEngine`, while `TwilightCoreEngine` must never import classes from downstream modules.
"""

target = ROOT / "README.md"
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(CONTENT.strip() + "\n", encoding="utf-8")
lines = target.read_text(encoding="utf-8").splitlines()
print(f"Written {len(lines)} lines to {target}")
