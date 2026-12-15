from pathlib import Path
import subprocess

ROOT = Path(r"C:\Projects")

DOCS = {
    "verblume-v2": (
        "# Verblume v2\n\n"
        "🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)\n\n"
        "Full-stack literary platform and social reader built with TypeScript and Python backend services.\n\n"
        "## Key Features\n"
        "- Interactive book publishing and reader workspace\n"
        "- Short-form literary feeds and community discussions\n"
        "- Modular TypeScript frontend and asynchronous Python API\n"
    ),
    "Swordtest": (
        "# Swordtest\n\n"
        "🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)\n\n"
        "3D melee combat prototype and physics-driven action system built with **Godot 4** and **GDScript**.\n\n"
        "## Key Features\n"
        "- Directional sword combat mechanics and hit detection\n"
        "- Character movement, dodge states, and animation state machines\n"
        "- Modular 3D scene architecture (`res://game_manager.tscn`)\n"
    ),
    "godot_souls": (
        "# Godot 3D Souls\n\n"
        "🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)\n\n"
        "3D Souls-like action RPG framework featuring procedural level generation and enemy AI in **Godot 4**.\n\n"
        "## Key Features\n"
        "- Stamina-based melee combat, lock-on targeting, and dodge rolls\n"
        "- Procedural arena and dungeon room generation\n"
        "- Modular enemy state machines (`res://main.tscn`)\n"
    ),
    "chaosvale": (
        "# Chaosvale\n\n"
        "🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)\n\n"
        "3D sandbox action-RPG and real-time strategy (RTS) simulation built in **Godot 4**.\n\n"
        "## Key Features\n"
        "- Hybrid third-person action combat and RTS unit command system\n"
        "- Dynamic world simulation across 67+ modular GDScript components\n"
        "- Resource gathering, base interactions, and AI factions\n"
    ),
}

def main() -> None:
    for proj, en_text in DOCS.items():
        pdir = ROOT / proj
        if not pdir.exists():
            continue
        rm = pdir / "README.md"
        ru = pdir / "README.ru.md"
        if rm.exists() and not ru.exists():
            old = rm.read_text("utf-8", errors="ignore")
            if any("а" <= ch.lower() <= "я" for ch in old):
                ru.write_text(old, encoding="utf-8")
        rm.write_text(en_text, encoding="utf-8")
        print(f"Updated {proj}/README.md")

if __name__ == "__main__":
    main()
