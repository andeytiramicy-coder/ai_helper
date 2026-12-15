from pathlib import Path

F = chr(96) * 3
B = "/".join(["https:", "", "img.shields.io", "badge"])
U = "/".join(["https:", "", "github.com", "andeytiramicy-coder"])

def _tree(root: Path, prefix: str = "") -> list[str]:
    skip = {".git", ".godot", ".import", "__pycache__"}
    items = sorted([p for p in root.iterdir() if p.name not in skip and not p.name.startswith(".") and p.suffix not in {".uid", ".import", ".bak"}], key=lambda p: (p.is_file(), p.name.lower()))
    lines = []
    for i, item in enumerate(items):
        last = i == len(items) - 1
        lines.append(f"{prefix}{'└── ' if last else '├── '}{item.name}{'/' if item.is_dir() else ''}")
        if item.is_dir():
            lines.extend(_tree(item, prefix + ("    " if last else "│   ")))
    return lines

proj = Path(r"C:\Projects\Swordtest")
tree_txt = "\n".join([f"{proj.name}/"] + (_tree(proj) if proj.exists() else ["├── project.godot", "├── player/", "├── combat/", "└── ai/"]))

readme = (
    "# ⚔️ Swordtest — Physics-Driven 3D Melee Combat Prototype\n\n"
    f"![Godot Engine]({B}/Godot_Engine-4.3+-478CBF?logo=godotengine&logoColor=white) "
    f"![GDScript]({B}/Language-GDScript-355570) "
    f"![Architecture]({B}/Modules-72_Scripts-238636) "
    f"![Genre]({B}/Genre-3D_Action_Combat-DC2626)\n\n"
    "> 🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)\n\n"
    "**Swordtest** is a modular 3D melee combat prototype engineered in **Godot 4 (GDScript)** across **72 decoupled scripts**. Rather than relying on static animation triggers, it implements continuous blade-sweep hit detection, directional strike angles, frame-accurate parry windows, tactile hit-stop feedback, and finite state machine (FSM) enemy AI.\n\n"
    "---\n\n"
    "## 🚀 Key Features\n\n"
    "- **Continuous Blade-Sweep Hit Detection (`combat/`)**\n"
    "  - Frame-independent raycast/shape sweeps along the weapon blade prevent high-speed swing tunneling.\n"
    "  - Supports directional attack angles, combo chaining, and per-strike stagger/poise values.\n"
    "- **Precision Parry & Stamina Economy (`player/` & `combat/`)**\n"
    "  - Active parry frames deflect incoming strikes, drain attacker posture, and open counter-attack windows.\n"
    "  - Stamina management governs sprinting, heavy combos, blocking, and invulnerability-frame (i-frame) dodges.\n"
    "- **Tactile Game Feel & Hit-Stop (`combat/`)**\n"
    "  - Micro time-dilation (hit-stop), directional camera impulse, and spark/impact cues reinforce weapon weight.\n"
    "- **State-Driven Enemy AI (`ai/`)**\n"
    "  - Decoupled Finite State Machines control strafing, distance spacing, attack telegraphing, and defensive reactions.\n\n"
    "---\n\n"
    "## 🏗 System Architecture\n\n"
    "| Subsystem | Directory / Files | Responsibility |\n"
    "| :--- | :--- | :--- |\n"
    "| **Arena & Signal Bus** | `game_manager.tscn`, `autoload/` | Root 3D combat arena, hit-stop time scaling, and global combat signal routing |\n"
    "| **Player Locomotion** | `player/` | Third-person camera orbit, root-motion/velocity movement, stamina pool, and i-frame dodges |\n"
    "| **Weapon & Combat FSM** | `combat/` | Combo state graphs, continuous blade sweeps, parry windows, and damage calculation |\n"
    "| **Enemy Behavior AI** | `ai/` | Modular enemy FSM states (Idle, Stalk, Telegraph, Attack, Staggered, Recover) |\n"
    "| **HUD & Debug Telemetry** | `ui/` | Stamina/posture gauges, state debug overlays, and frame-window visualizers |\n\n"
    "---\n\n"
    "## 🎮 Controls & Combat Mechanics\n\n"
    "| Action | Input (Keyboard & Mouse) | Combat Effect |\n"
    "| :--- | :--- | :--- |\n"
    "| **Move / Sprint** | `W A S D` + `Shift` | Omni-directional movement; sprinting consumes stamina |\n"
    "| **Light Slash / Combo** | `Left Mouse Button` | Fast directional sword strikes; chainable up to 4-hit combos |\n"
    "| **Heavy / Thrust Attack** | `Shift + LMB` / `Hold LMB` | High-poise breaker strike with extended reach |\n"
    "| **Guard / Timed Parry** | `Right Mouse Button` | Blocks incoming damage; tapping right before impact triggers a Parry |\n"
    "| **Dodge Roll (i-frames)** | `Space` | Evades sweeps with brief invulnerability frames |\n"
    "| **Target Lock-On** | `Middle Mouse / Tab` | Locks camera orientation onto the active opponent |\n\n"
    "---\n\n"
    "## 🛠 Quick Start\n\n"
    "1. **Clone the repository:**\n"
    f"{F}bash\ngit clone {U}/Swordtest.git\ncd Swordtest\n{F}\n"
    "2. **Open in Godot Engine 4.3+:**\n"
    "   - Launch **Godot 4.3** (or newer), click **Import**, and select `project.godot`.\n"
    "   - Press **F5** to launch the 3D combat arena.\n\n"
    "---\n\n"
    "## 📂 Project Structure\n\n"
    f"{F}text\n{tree_txt}\n{F}\n"
)

if proj.exists():
    (proj / "README.md").write_text(readme, encoding="utf-8")
