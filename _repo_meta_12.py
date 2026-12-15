from _meta_p1 import PART1
from _meta_p2 import PART2

F = chr(96) * 3
PROFILE_BIO = "Software Engineer | Python, TypeScript, Java 21 & Godot 4 | AI Automation, Backend Systems & 3D Game Architecture"

PROFILE_README = (
    "# Hi, I'm Andrey\n\n"
    "**Software Engineer** specializing in **AI-driven developer tooling, asynchronous Python/TypeScript backends, Java 21 server plugins, and 3D game systems in Godot 4**.\n\n"
    "- **Focus Areas:** Autonomous code generation pipelines, AST validation, high-concurrency APIs, and modular 3D combat/simulation engines.\n"
    "- **Core Stack:** `Python 3.11+` | `TypeScript` | `Java 21` | `Godot 4 (GDScript)` | `FastAPI` | `aiogram 3` | `SQLite / SQL` | `Git / CI`\n"
    "- **Open to:** Remote Software Engineering roles (Backend, Full-Stack, AI Tooling, or Game Engineering).\n\n"
    "## Featured Engineering Work\n\n"
    "- **[ai_helper](https://github.com)** — Autonomous AI code factory & multi-project control center with AST validation and remote mobile bridge.\n"
    "- **[TwilightFox-Plugins](https://github.com)** — Modular 10-plugin RPG & 3D action ecosystem for PaperMC 1.21+ (Java 21).\n"
    "- **[verblume-v2](https://github.com)** — Full-stack literary publishing platform and social reader built with TypeScript and Python.\n"
    "- **[Swordtest](https://github.com)** & **[chaosvale](https://github.com)** — Decoupled 3D melee combat and hybrid Action-RTS frameworks in Godot 4 (67–72 GDScript modules).\n"
)

def build_all_meta() -> dict[str, dict]:
    merged = {**PART1, **PART2}
    result: dict[str, dict] = {}
    for slug, (title, stack, desc, b1, b2, topics, arch, run_cmd, ru_desc) in merged.items():
        rows = "\n".join(f"| `{k}` | {v} |" for k, v in arch)
        readme_en = (
            f"# {title}\n\n{desc}\n\n"
            f"![Stack](https://shields.io{b1})\n"
            f"![Component](https://shields.io{b2})\n"
            f"![Status](https://shields.io)\n\n"
            f"> 🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)\n\n"
            f"## Key Engineering Highlights\n\n"
            f"- **Modular Architecture** — clean separation between core domain logic, external I/O adapters, and configuration.\n"
            f"- **Production Reliability** — structured error handling, fault-tolerant retries, and reproducible setup.\n\n"
            f"## System Architecture (`{stack}`)\n\n"
            f"| Module / Path | Responsibility |\n| :--- | :--- |\n{rows}\n\n"
            f"## Quick Start\n\n{F}bash\ngit clone https://github.com/andeytiramicy-coder/{slug}.git\ncd {slug}\n{run_cmd}\n{F}\n"
        )
        readme_ru = (
            f"# {title}\n\n{ru_desc}\n\n"
            f"> 🇬🇧 [English version](README.md) | 🇷🇺 **Русская версия**\n\n"
            f"## Быстрый запуск\n{F}bash\n{run_cmd}\n{F}\n"
        )
        result[slug] = {"description": desc, "topics": topics, "readme_en": readme_en, "readme_ru": readme_ru}
    return result
