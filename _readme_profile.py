B = "https://shields.io"
U = "https://github.com"

def get_profile_readme() -> str:
    badges = (
        f"![Python]({B}Python-3.11+-3776AB?logo=python&logoColor=white) "
        f"![TypeScript]({B}TypeScript-3178C6?logo=typescript&logoColor=white) "
        f"![Java]({B}Java-21-ED8B00?logo=openjdk&logoColor=white) "
        f"![Godot]({B}Godot-4.3+-478CBF?logo=godotengine&logoColor=white) "
        f"![FastAPI]({B}FastAPI-009688?logo=fastapi&logoColor=white) "
        f"![SQLite]({B}SQLite-003B57?logo=sqlite&logoColor=white)"
    )
    return (
        "# Hi, I'm Andrey\n\n"
        "**Software Engineer** specializing in **AI-driven developer tooling, asynchronous Python/TypeScript backends, Java 21 server plugins, and 3D game architecture in Godot 4**.\n\n"
        f"{badges}\n\n"
        "## About Me\n\n"
        "- **Backend & Automation:** Designing fault-tolerant async APIs, ETL data pipelines, and AST-verified AI code generation systems.\n"
        "- **Game & Plugin Engineering:** Building decoupled finite state machines, 3D melee combat prototypes, and multi-module PaperMC 1.21+ RPG ecosystems.\n"
        "- **Availability:** Open to remote Software Engineering opportunities (Backend, Full-Stack, AI Tooling, or Game Engineering).\n\n"
        "## Featured Engineering Projects\n\n"
        f"- **[ai_helper]({U}ai_helper)** — Autonomous AI code factory & multi-project control center with AST syntax validation and mobile bridge.\n"
        f"- **[TwilightFox-Plugins]({U}TwilightFox-Plugins)** — Modular 10-plugin RPG & 3D action ecosystem for PaperMC 1.21+ (Java 21).\n"
        f"- **[verblume-v2]({U}verblume-v2)** — Full-stack literary publishing platform and social reader built with TypeScript and async Python.\n"
        f"- **[Swordtest]({U}Swordtest)** & **[chaosvale]({U}chaosvale)** — Physics-driven 3D melee combat and hybrid Action-RTS frameworks in Godot 4.\n"
        f"- **[Hunterjob]({U}Hunterjob)** & **[builders_parser]({U}builders_parser)** — High-throughput web scrapers with DNS/MX verification and SQLite/Excel pipelines.\n\n"
        "## Engineering Principles\n\n"
        "- **Modular Decoupling:** Clean separation between domain logic, I/O adapters, and persistence layers.\n"
        "- **Automated Verification:** Strict syntax checks, deduplication gates, and reproducible builds.\n"
    )
