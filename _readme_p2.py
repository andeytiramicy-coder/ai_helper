from _readme_p1 import _doc

def gen_p2() -> dict[str, str]:
    return {
        "chaosvale": _doc(
            "chaosvale", "Chaosvale — 3D Sandbox Action-RPG & RTS",
            "Godot-4.3+-478CBF?logo=godotengine&logoColor=white", "Modules-67_Scripts-D97706",
            "Hybrid 3D sandbox combining third-person hero combat with real-time strategy (RTS) squad command and base economy in Godot 4.",
            ["**Dual-Mode Gameplay** — seamless transition between third-person action combat and top-down RTS command.", "**Autonomous AI Factions** — resource gathering, base building, and tactical squad coordination.", "**Modular Architecture** — 67 decoupled GDScript systems connected via event signals."],
            [("main.tscn", "3D sandbox world and faction simulation root"), ("rts/", "Squad selection, tactical camera, and command queue"), ("combat/", "Hero melee/ranged combat and projectile physics"), ("economy/", "Resource nodes, structures, and AI economy")],
            "Open project.godot in Godot 4.3+ and press F5",
        ),
        "verblume-v2": _doc(
            "verblume-v2", "Verblume v2 — Literary Publishing & Social Reader",
            "TypeScript-React-3178C6?logo=typescript&logoColor=white", "Backend-Python_API-3776AB",
            "Full-stack literary publishing platform and social reader engineered with a TypeScript frontend and asynchronous Python REST APIs.",
            ["**Distraction-Free Reader** — responsive typography, chapter navigation, and personal bookshelves.", "**Social Literary Feeds** — real-time author updates, reviews, and inline reader discussions.", "**Async Python Backend** — high-concurrency REST API with structured relational data models."],
            [("frontend/", "TypeScript reader workspace, feeds, and shelves"), ("main.py", "Asynchronous Python API server and authentication"), ("models/", "Relational schemas for books, chapters, and comments")],
            "python main.py",
        ),
        "TwilightFox-Plugins": _doc(
            "TwilightFox-Plugins", "TwilightFox Plugins — PaperMC 1.21+ RPG Ecosystem",
            "Java-21-ED8B00?logo=openjdk&logoColor=white", "PaperMC-1.21+-2EA043",
            "Modular 10-plugin RPG and 3D action ecosystem for PaperMC 1.21+ (Java 21) featuring custom items, races, bosses, and automated JAR builds.",
            ["**Shared Core Engine** — centralized RPG stats, custom item registry, and cross-plugin event bus.", "**Rich Gameplay Modules** — playable races, skill trees, custom brewing, artifacts, and world events.", "**Automated Multi-Build** — single-command Python orchestrator compiling all 10 Gradle/Maven plugins."],
            [("TwilightCoreEngine/", "Shared RPG framework, custom items, and event bus"), ("TwilightBreweryAddon/", "Custom brewing recipes and status effect engine"), ("TwilightRaces & Artifacts/", "Playable races, skill trees, and relic gear"), ("build_all.py", "Automated multi-plugin JAR build pipeline")],
            "python build_all.py",
        ),
        "wb_stocks_service": _doc(
            "wb_stocks_service", "WB Stocks Service — Wildberries Inventory Analytics",
            "Python-Asyncio-3776AB?logo=python&logoColor=white", "REST_API-Integration-CB11AB",
            "Asynchronous marketplace warehouse and inventory analytics microservice for Wildberries with automated low-stock alerting.",
            ["**Resilient API Client** — async HTTP polling with exponential backoff and rate-limit compliance.", "**Turnover Analytics** — tracks warehouse stock velocity and forecasts depletion windows.", "**Automated Alerts** — instant notifications when SKU inventory drops below safety thresholds."],
            [("main.py", "Async scheduler and analytics pipeline runner"), ("wb_client.py", "Fault-tolerant Wildberries REST API client"), ("storage.py", "Historical inventory snapshots and metrics")],
            "python main.py",
        ),
        "my_bot": _doc(
            "my_bot", "My Bot — Asynchronous Telegram AI Assistant",
            "aiogram-3.x-26A5E4?logo=telegram&logoColor=white", "Storage-SQLite-003B57",
            "Asynchronous Telegram AI assistant built with Python and aiogram 3 featuring persistent SQLite memory and background channel monitoring.",
            ["**Persistent Dialogue Memory** — per-user multi-turn conversation context stored in SQLite.", "**Background Channel Watcher** — monitors target Telegram channels and delivers keyword-filtered digests.", "**Pluggable LLM Adapter** — supports local Ollama models and OpenAI-compatible cloud APIs."],
            [("main.py", "Bot dispatcher, routers, and polling lifecycle"), ("memory.py", "Per-user SQLite conversational context store"), ("watcher.py", "Background channel monitor and keyword filter"), ("llm_client.py", "Unified adapter for local and cloud LLMs")],
            "python main.py",
        ),
        "Verblume": _doc(
            "Verblume", "Verblume — Offline-Capable Literary PWA",
            "PWA-Offline_Ready-5A0FC8?logo=pwa&logoColor=white", "Backend-Python_Flask-000000",
            "Progressive Web App (PWA) for book publishing, short-form literary feeds, messaging, and AI reading assistance with offline caching.",
            ["**Offline-First PWA** — Service Worker caching enables seamless reading without network access.", "**Integrated Social & AI** — built-in reader messaging, short posts, and AI writing tools.", "**Lightweight Flask Core** — fast server-side rendering and SQLite persistence."],
            [("app.py", "Flask web server, REST endpoints, and session auth"), ("database.py", "SQLite storage for books, messages, and profiles"), ("static/", "Service Worker, offline cache, and mobile UI")],
            "python app.py",
        ),
    }
