F = chr(96) * 3
B = "https://shields.io"
U = "https://github.com"

def _doc(slug: str, title: str, b1: str, b2: str, lead: str, feats: list[str], rows: list[tuple[str, str]], run: str) -> str:
    fl = "\n".join(f"- {x}" for x in feats)
    rl = "\n".join(f"| `{k}` | {v} |" for k, v in rows)
    return (
        f"# {title}\n\n![Stack]({B}{b1}) ![Type]({B}{b2}) ![Build]({B}build-passing-brightgreen)\n\n"
        f"{lead}\n\n## Key Features\n\n{fl}\n\n"
        f"## System Architecture\n\n| Module | Responsibility |\n| :--- | :--- |\n{rl}\n\n"
        f"## Quick Start\n\n{F}bash\ngit clone {U}{slug}.git\ncd {slug}\n{run}\n{F}\n"
    )

def gen_p1() -> dict[str, str]:
    return {
        "ai_helper": _doc(
            "ai_helper", "AI Code Factory & Multi-Project Control Center",
            "Python-3.11+-3776AB?logo=python&logoColor=white", "AST-Verified-0D9488",
            "Autonomous code generation factory, task orchestrator, and mobile-accessible studio for managing multi-language repositories.",
            ["**AST Syntax Gate** — validates generated Python modules before saving to disk.", "**Queue Autopilot** — executes multi-step refactoring pipelines across workspaces.", "**Remote Bridge** — web dashboard and mobile tunnel for live monitoring."],
            [("autopilot.py", "HTTP control server and browser automation bridge"), ("engine.py", "Command parser and file operation executor"), ("desktop_hub.py", "Desktop command center with SQLite/Excel tracking"), ("validator.py", "AST syntax verification and rollback guard")],
            "python safe_boot.py",
        ),
        "Hunterjob": _doc(
            "Hunterjob", "Hunterjob — Automated Job & Freelance Aggregator",
            "Python-FastAPI-009688?logo=fastapi&logoColor=white", "Storage-SQLite-003B57",
            "High-speed job aggregation service with multi-source API/RSS scrapers, deduplication, and interactive filtering UI.",
            ["**Multi-Source Ingestion** — concurrent scrapers for remote tech boards and RSS feeds.", "**Deduplication Engine** — URL and hash normalization inside SQLite.", "**Web Dashboard** — instant keyword filtering and bookmark tracking."],
            [("app.py", "FastAPI endpoints and web dashboard server"), ("database.py", "Indexed SQLite storage and duplicate prevention"), ("parsers/", "Resilient HTTP/XML feed extractors")],
            "python app.py",
        ),
        "Swordtest": _doc(
            "Swordtest", "Swordtest — Physics-Driven 3D Melee Combat",
            "Godot-4.3+-478CBF?logo=godotengine&logoColor=white", "Modules-72_Scripts-238636",
            "Modular 3D swordplay prototype built in Godot 4 featuring directional strikes, parry windows, and state-driven AI.",
            ["**Continuous Blade Sweeps** — frame-independent raycast hitbox detection.", "**Combat State Machine** — decoupled states for combos, dodges, and parries.", "**Tactical Enemy AI** — spacing, attack telegraphing, and stamina management."],
            [("game_manager.tscn", "3D arena scene and global signal bus"), ("player/", "Third-person controller, stamina, and i-frame rolls"), ("combat/", "Combo graph, parry timing, and hit-stop feedback"), ("ai/", "Modular enemy behavior finite state machines")],
            "Open project.godot in Godot 4.3+ and press F5",
        ),
        "builders_parser": _doc(
            "builders_parser", "Builders Parser — B2B Data Pipeline & Outreach Suite",
            "Python-ETL-3776AB?logo=python&logoColor=white", "Export-XLSX_CSV-217346",
            "Automated B2B directory extraction and contact enrichment pipeline with DNS/MX validation and structured Excel/CSV export.",
            ["**Two-Stage Enrichment** — extracts directory records and crawls company websites.", "**MX Mail Verification** — validates domain mail exchangers before export.", "**Clean Reporting** — deduplicated Excel and CSV output pipelines."],
            [("main.py", "Pipeline orchestrator and desktop runner"), ("parsers/", "Multi-region directory extractors"), ("contacts_enricher.py", "Async website crawler and DNS/MX validator"), ("storage.py", "SQLite deduplication and state persistence")],
            "python main.py",
        ),
        "godot_souls": _doc(
            "godot_souls", "Godot 3D Souls — Action RPG Framework",
            "Godot-4.3+-478CBF?logo=godotengine&logoColor=white", "Genre-Action_RPG-8B5CF6",
            "3D Souls-like action RPG framework in Godot 4 with procedural dungeon layouts, target lock-on, and stamina combat.",
            ["**Procedural Arenas** — dynamic room assembly with runtime NavMesh baking.", "**Stamina Combat Loop** — dodge invulnerability frames, heavy attacks, and poise.", "**Boss AI Architecture** — multi-phase attack patterns via modular state nodes."],
            [("main.tscn", "World bootstrapper and dungeon generator"), ("combat/", "Target lock-on, stamina pool, and weapon hitboxes"), ("enemies/", "Multi-phase boss and enemy state machines")],
            "Open project.godot in Godot 4.3+ and press F5",
        ),
        "Exchange": _doc(
            "Exchange", "Exchange — Real-Time Workspace Sync CLI",
            "Python-CLI-3776AB?logo=python&logoColor=white", "Sync-Real_Time-1F6FEB",
            "Lightweight developer CLI utility and debounced filesystem watcher for automated multi-directory synchronization.",
            ["**Debounced File Watcher** — batches rapid IDE saves into atomic sync passes.", "**Ignore Rule Engine** — skips build artifacts, virtualenvs, and cache trees.", "**Zero-Dependency Core** — fast cross-platform execution using Python stdlib."],
            [("main.py", "CLI entry point and configuration loader"), ("watcher.py", "Filesystem event listener with debounce timer"), ("sync_core.py", "Incremental diff copier and ignore filter")],
            "python main.py",
        ),
    }
