import re
import subprocess
import sys
from pathlib import Path
import push_big_readmes

HELPER = Path(r"C:\Projects\ai_helper")
ROOT = Path(r"C:\Projects")
USER = "andeytiramicy-coder"
GH_BASE = "/".join(["https:", "", "github.com", USER])
SH_BASE = "/".join(["https:", "", "img.shields.io", "badge"])
REPOS = [
    "ai_helper", "Hunterjob", "Swordtest", "builders_parser",
    "godot_souls", "Exchange", "chaosvale", "verblume-v2",
    "TwilightFox-Plugins", "wb_stocks_service", "my_bot", "Verblume",
]

def run_generators() -> None:
    scripts = sorted(HELPER.glob("_write_*_readme.py")) + [
        HELPER / "gen_hunterjob_rm.py",
        HELPER / "gen_swordtest_rm.py",
    ]
    for scr in scripts:
        if scr.exists() and scr.name != "_write_swordtest_readme.py":
            subprocess.run([sys.executable, str(scr)], cwd=str(HELPER))

def clean_readmes() -> None:
    for slug in REPOS:
        rm = ROOT / slug / "README.md"
        if not rm.exists():
            continue
        txt = rm.read_text(encoding="utf-8", errors="ignore")
        txt = txt.replace("git clone https://github.com", f"git clone {GH_BASE}/{slug}.git\n")
        txt = txt.replace(f"git clone https://github.com{slug}.git", f"git clone {GH_BASE}/{slug}.git")
        txt = re.sub(r"\(https://shields\.io\)", f"({SH_BASE}/{slug}-active-2EA043)", txt)
        if slug == "ai_helper" and "## 📂 Архитектура проекта" in txt:
            txt = txt.split("## 📂 Архитектура проекта")[0].rstrip() + "\n"
        rm.write_text(txt, encoding="utf-8")

def main() -> None:
    run_generators()
    clean_readmes()
    push_big_readmes.push_all()

if __name__ == "__main__":
    main()
