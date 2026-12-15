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

_M_PART2 = {
    "chaosvale": (
        "Chaosvale 3D Action-RTS",
        "Godot 4 • GDScript",
        "Hybrid 3D sandbox action-RPG and real-time strategy (RTS) simulation built across 67 modular GDScript components.",
        "Godot_Engine-4.3+-478CBF?logo=godotengine&logoColor=white",
        "Architecture-67_Modules-D97706",
        ["godot4", "gdscript", "gamedev", "rts", "simulation", "action-rpg"],
        [
            ("main.tscn", "3D sandbox world and faction simulation coordinator"),
            ("rts/", "Squad selection, tactical camera, and unit command queue"),
            ("combat/", "Third-person hero combat and projectile physics"),
            ("economy/", "Resource gathering, base structures, and AI factions"),
        ],
        "Open project.godot in Godot 4.3+ and press F5",
        "3D-песочница, объединяющая экшен-RPG от третьего лица и стратегию (RTS) на Godot 4.",
    ),
    "verblume-v2": (
        "Verblume v2",
        "TypeScript • Python",
        "Full-stack literary publishing platform and social reader engineered with TypeScript frontend and async Python APIs.",
        "TypeScript-React-3178C6?logo=typescript&logoColor=white",
        "Backend-Python_API-3776AB",
        ["typescript", "python", "fullstack", "web-app", "social-platform", "reader"],
        [
            ("frontend/", "TypeScript reader workspace, feeds, and interactive shelves"),
            ("main.py", "Asynchronous Python REST API and auth layer"),
            ("models/", "Relational schemas for books, chapters, and discussions"),
        ],
        "python main.py",
        "Полнофункциональная литературная платформа и социальная читалка на TypeScript и Python.",
    ),
    "TwilightFox-Plugins": (
        "TwilightFox Plugins",
        "Java 21 • PaperMC 1.21+",
        "Modular 10-plugin RPG & 3D action ecosystem for PaperMC 1.21+ (Java 21) with custom rigs, bosses, and economy.",
        "Java-21-ED8B00?logo=openjdk&logoColor=white",
        "PaperMC-1.21+-2EA043",
        ["java", "java-21", "papermc", "minecraft-plugin", "rpg-engine", "game-server"],
        [
            ("TwilightCoreEngine/", "Shared RPG framework, custom items, and event bus"),
            ("TwilightBreweryAddon/", "Custom brewing recipes and status effect engine"),
            ("TwilightRaces & Artifacts/", "Playable races, skill trees, and relic gear"),
            ("build_all.py", "Automated multi-module Gradle/Maven JAR build pipeline"),
        ],
        "python build_all.py",
        "Модульная экосистема из 10 RPG-плагинов для PaperMC 1.21+ на Java 21.",
    ),
    "wb_stocks_service": (
        "WB Stocks Service",
        "Python • Async REST API",
        "Asynchronous Wildberries marketplace inventory & warehouse analytics microservice with automated low-stock alerts.",
        "Python-Asyncio-3776AB?logo=python&logoColor=white",
        "REST_API-Integration-CB11AB",
        ["python", "asyncio", "rest-api", "ecommerce", "analytics", "microservice"],
        [
            ("main.py", "Async scheduler and analytics pipeline entry point"),
            ("wb_client.py", "Fault-tolerant HTTP client with rate-limit handling"),
            ("storage.py", "Historical inventory snapshots and turnover metrics"),
        ],
        "python main.py",
        "Асинхронный микросервис аналитики остатков и складов Wildberries.",
    ),
    "my_bot": (
        "My Bot AI Assistant",
        "Python • aiogram 3",
        "Asynchronous Telegram AI assistant bot (aiogram 3) with persistent SQLite memory and background channel monitoring.",
        "aiogram-3.x-26A5E4?logo=telegram&logoColor=white",
        "Storage-SQLite-003B57",
        ["python", "aiogram", "telegram-bot", "llm", "sqlite", "ai-assistant"],
        [
            ("main.py", "Bot dispatcher, routers, and graceful polling lifecycle"),
            ("memory.py", "Per-user SQLite multi-turn dialogue context store"),
            ("watcher.py", "Background channel monitor with keyword digest rules"),
            ("llm_client.py", "Adapter for OpenAI-compatible and local Ollama LLMs"),
        ],
        "python main.py",
        "Асинхронный Telegram ИИ-ассистент на aiogram 3 с памятью в SQLite и мониторингом каналов.",
    ),
    "Verblume": (
        "Verblume PWA",
        "JavaScript • Python Flask",
        "Offline-capable Progressive Web App (PWA) for book publishing, short-form literary feeds, messaging, and AI assistance.",
        "PWA-Offline_Ready-5A0FC8?logo=pwa&logoColor=white",
        "Backend-Python_Flask-000000",
        ["javascript", "python", "flask", "pwa", "sqlite", "web-app"],
        [
            ("app.py", "Flask web server, REST endpoints, and session auth"),
            ("database.py", "SQLite storage for books, chats, and user profiles"),
            ("static/", "Service worker, offline cache, and mobile-first UI"),
        ],
        "python app.py",
        "PWA-приложение с офлайн-режимом для публикации и чтения книг, мессенджера и ИИ-ассистента.",
    ),
}

_M.update(_M_PART2)


def build_all_meta() -> dict[str, dict]:
    result: dict[str, dict] = {}
    for slug, (title, stack, desc, b1, b2, topics, arch, run_cmd, ru_desc) in _M.items():
        rows = "\n".join(f"| `{k}` | {v} |" for k, v in arch)
        readme_en = dedent(f"""\
            # {title}

            {desc}

            ![Stack](https://shields.io{b1})
            ![Component](https://shields.io{b2})
            ![Status](https://shields.io)

            > 🇬🇧 **English** | 🇷🇺 [Русская версия](README.ru.md)

            ## Key Engineering Highlights

            - **Modular Architecture** — clean separation between core domain logic, external I/O adapters, and configuration.
            - **Production Reliability** — structured error handling, fault-tolerant retries, and reproducible setup.
            - **Maintainable Codebase** — typed interfaces and concise modules designed for rapid onboarding.

            ## System Architecture (`{stack}`)

            | Module / Path | Responsibility |
            | :--- | :--- |
            {rows}

            ## Quick Start

            ```bash
            git clone https://github.com{slug}.git
            cd {slug}
            {run_cmd}
            ```
        """).strip() + "\n"
        readme_ru = dedent(f"""\
            # {title}

            {ru_desc}

            > 🇬🇧 [English version](README.md) | 🇷🇺 **Русская версия**

            ## Быстрый запуск
            ```bash
            {run_cmd}
            ```
        """).strip() + "\n"
        result[slug] = {
            "description": desc,
            "topics": topics,
            "readme_en": readme_en,
            "readme_ru": readme_ru,
        }
    return result
