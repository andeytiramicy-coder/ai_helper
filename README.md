# AI Code Factory & Multi-Project Control Center

![Stack](https://shields.ioPython-3.11+-3776AB?logo=python&logoColor=white) ![Type](https://shields.ioAST-Verified-0D9488) ![Build](https://shields.iobuild-passing-brightgreen)

Autonomous code generation factory, task orchestrator, and mobile-accessible studio for managing multi-language repositories.

## Key Features

- **AST Syntax Gate** — validates generated Python modules before saving to disk.
- **Queue Autopilot** — executes multi-step refactoring pipelines across workspaces.
- **Remote Bridge** — web dashboard and mobile tunnel for live monitoring.

## System Architecture

| Module | Responsibility |
| :--- | :--- |
| `autopilot.py` | HTTP control server and browser automation bridge |
| `engine.py` | Command parser and file operation executor |
| `desktop_hub.py` | Desktop command center with SQLite/Excel tracking |
| `validator.py` | AST syntax verification and rollback guard |

## Quick Start

```bash
git clone https://github.comai_helper.git
cd ai_helper
python safe_boot.py
```
