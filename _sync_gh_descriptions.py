import subprocess

REPOS = {
    "ai_helper": "Autonomous AI Code Factory & Desktop Control Center for multi-project automation and AST validation.",
    "TwilightFox-Plugins": "Modular RPG & 3D Action plugin ecosystem for PaperMC 1.21+ (Java 21) with custom rigs, bosses, and physics.",
    "my_bot": "Asynchronous Telegram AI assistant bot (aiogram 3) with SQLite memory and background channel monitoring.",
    "verblume-v2": "Full-stack literary platform and social reader built with TypeScript and Python backend services.",
    "Exchange": "Lightweight CLI developer tool and real-time file watcher for automated workspace synchronization.",
    "Swordtest": "3D melee combat prototype and physics-driven action system built with Godot 4 and GDScript.",
    "godot_souls": "3D Souls-like action RPG framework with procedural level generation and enemy AI in Godot 4.",
    "chaosvale": "3D sandbox action-RPG and real-time strategy (RTS) simulation built in Godot 4.",
}

for repo, desc in REPOS.items():
    res = subprocess.run(
        ["gh", "repo", "edit", f"andeytiramicy-coder/{repo}", "--description", desc],
        capture_output=True,
        text=True,
    )
    print(repo, "OK" if res.returncode == 0 else res.stderr.strip())
