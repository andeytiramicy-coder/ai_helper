from textwrap import dedent

PROFILE_BIO = "Software Engineer | Python, TypeScript, Java 21 & Godot 4 | AI Automation, Backend Systems & 3D Game Architecture"

PROFILE_README = dedent("""\
    # Hi, I'm Andrey

    **Software Engineer** specializing in **AI-driven developer tooling, asynchronous Python/TypeScript backends, Java 21 server plugins, and 3D game systems in Godot 4**.

    - **Focus Areas:** Autonomous code generation pipelines, AST validation, high-concurrency APIs, and modular 3D combat/simulation engines.
    - **Core Stack:** `Python 3.11+` | `TypeScript` | `Java 21` | `Godot 4 (GDScript)` | `FastAPI` | `aiogram 3` | `SQLite / SQL` | `Git / CI`
    - **Open to:** Remote Software Engineering roles (Backend, Full-Stack, AI Tooling, or Game Engineering).

    ## Featured Engineering Work

    - **[ai_helper](https://github.com)** — Autonomous AI code factory & multi-project control center with AST validation and remote mobile bridge.
    - **[TwilightFox-Plugins](https://github.com)** — Modular 10-plugin RPG & 3D action ecosystem for PaperMC 1.21+ (Java 21).
    - **[verblume-v2](https://github.com)** — Full-stack literary publishing platform and social reader built with TypeScript and Python.
    - **[Swordtest](https://github.com)** & **[chaosvale](https://github.com)** — Decoupled 3D melee combat and hybrid Action-RTS frameworks in Godot 4 (67–72 GDScript modules).
""").strip() + "\n"

_M = {
    "ai_helper": (
        "AI Code Factory",
        "Python 3.11+",
        "Autonomous AI code factory & multi-project control center with AST validation, Git automation, and remote mobile bridge.",
        "Python-3.11+-3776AB?logo=python&logoColor=white",
        "AST-Validation-0D9488",
        ["python", "ai-agents", "code-generation", "ast", "developer-tools", "automation"],
        [
            ("autopilot.py", "HTTP control server (port 8765) and mobile web studio"),
            ("engine.py", "Task queue orchestrator and structured command parser"),
            ("desktop_hub.py", "Desktop command center with live terminal and SQLite/Excel tracker"),
            ("task_watcher.py", "Continuous syntax auditing and workspace health monitor"),
        ],
        "python safe_boot.py",
        "Автономная фабрика кода на базе ИИ и центр управления проектами с AST-валидацией.",
    ),
    "Hunterjob": (
        "Hunterjob Aggregator",
        "Python • FastAPI / SQLite",
        "Automated job & freelance aggregator with multi-source API/RSS scrapers, deduplication, and web dashboard.",
        "Python-FastAPI-009688?logo=fastapi&logoColor=white",
        "Database-SQLite-003B57",
        ["python", "fastapi", "sqlite", "web-scraping", "job-board", "etl"],
        [
            ("app.py", "REST API and interactive job filtering dashboard"),
            ("database.py", "SQLite persistence, indexing, and duplicate filtering"),
            ("parsers/", "Resilient HTTP/XML scrapers with custom SSL/header handling"),
            ("static/", "Lightweight frontend search and bookmarking UI"),
        ],
        "python app.py",
        "Агрегатор вакансий и фриланс-заказов с парсерами и веб-дашбордом.",
    ),
    "Swordtest": (
        "Swordtest 3D Combat",
        "Godot 4 • GDScript",
        "Physics-driven 3D melee combat prototype featuring directional swordplay, parry timing, and modular FSM architecture.",
        "Godot_Engine-4.3+-478CBF?logo=godotengine&logoColor=white",
        "Architecture-72_Modules-238636",
        ["godot4", "gdscript", "gamedev", "3d-game", "combat-system", "state-machine"],
        [
            ("game_manager.tscn", "Root 3D combat arena and global signal coordinator"),
            ("player/", "Third-person locomotion, stamina economy, and i-frame dodges"),
            ("combat/", "Combo trees, continuous blade sweeps, and hit-stop feedback"),
            ("ai/", "State-driven enemy AI with attack telegraphing and spacing"),
        ],
        "Open project.godot in Godot 4.3+ and press F5",
        "3D-прототип ближнего боя на мечах с физическими хитбоксами на Godot 4.",
    ),
    "builders_parser": (
        "Builders Parser",
        "Python • Data Pipeline",
        "High-throughput B2B construction directory scraper with data normalization, deduplication, and Excel/CSV export.",
        "Python-ETL-3776AB?logo=python&logoColor=white",
        "Export-XLSX_CSV-217346",
        ["python", "web-scraping", "etl", "data-pipeline", "automation", "excel"],
        [
            ("main.py", "Pipeline orchestrator and CLI runner"),
            ("parsers/", "Multi-page directory extractors with retry backoff"),
            ("normalizer.py", "Phone, tax ID, and address standardization"),
            ("exporter.py", "Structured Excel and CSV report builder"),
        ],
        "python main.py",
        "Парсер строительных компаний с нормализацией данных и экспортом в Excel/CSV.",
    ),
    "godot_souls": (
        "Godot 3D Souls",
        "Godot 4 • GDScript",
        "3D Souls-like action RPG framework with procedural dungeon generation, stamina combat, and modular enemy AI.",
        "Godot_Engine-4.3+-478CBF?logo=godotengine&logoColor=white",
        "Genre-Action_RPG-8B5CF6",
        ["godot4", "gdscript", "gamedev", "souls-like", "procedural-generation", "3d-rpg"],
        [
            ("main.tscn", "World bootstrapper and procedural arena loader"),
            ("combat/", "Stamina melee combat, target lock-on, and dodge rolls"),
            ("world/", "Procedural room layout and navigation mesh setup"),
            ("enemies/", "Modular boss and enemy behavior state machines"),
        ],
        "Open project.godot in Godot 4.3+ and press F5",
        "3D Souls-like экшен-RPG фреймворк с процедурной генерацией уровней на Godot 4.",
    ),
    "Exchange": (
        "Exchange Workspace Sync",
        "Python • CLI Utility",
        "Lightweight CLI developer tool and real-time file watcher for automated multi-directory workspace synchronization.",
        "Python-CLI-3776AB?logo=python&logoColor=white",
        "Sync-Real_Time-1F6FEB",
        ["python", "cli", "file-watcher", "developer-tools", "automation", "sync"],
        [
            ("main.py", "CLI argument parser and sync session runner"),
            ("watcher.py", "Low-overhead filesystem event monitor with debouncing"),
            ("sync_core.py", "Incremental diff copier and ignore-pattern engine"),
        ],
        "python main.py",
        "Лёгкая CLI-утилита и наблюдатель файлов для синхронизации рабочих папок.",
    ),
}
