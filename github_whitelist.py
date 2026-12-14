import json
import subprocess
from pathlib import Path

CFG_PATH = Path(__file__).resolve().parent / "github_whitelist.json"

DEFAULT_ALLOWED = {
    "verblume-v2",
    "builders_parser",
    "Hunterjob",
    "chaosvale",
    "Swordtest",
    "godot_souls",
    "TwilightArtifacts",
    "TwilightBreweryAddon",
    "TwilightCrafts",
    "TwilightEvents",
    "TwilightFurniture",
    "TwilightHub",
    "TwilightProfessions",
    "TwilightRaces",
    "TwilightResourceWorld",
    "TwilightShop",
}

def load_whitelist() -> set[str]:
    if not CFG_PATH.exists():
        save_whitelist(DEFAULT_ALLOWED)
        return set(DEFAULT_ALLOWED)
    try:
        data = json.loads(CFG_PATH.read_text("utf-8"))
        return set(data.get("allowed", []))
    except Exception:
        return set(DEFAULT_ALLOWED)

def save_whitelist(allowed: set[str]) -> None:
    CFG_PATH.write_text(json.dumps({"allowed": sorted(allowed)}, ensure_ascii=False, indent=2), encoding="utf-8")

def is_project_allowed(proj_name: str) -> bool:
    return proj_name in load_whitelist()

def toggle_project_allowed(proj_name: str) -> bool:
    allowed = load_whitelist()
    if proj_name in allowed:
        allowed.remove(proj_name)
        state = False
    else:
        allowed.add(proj_name)
        state = True
    save_whitelist(allowed)
    return state

def clean_and_prepare_repo(proj: Path) -> str:
    gi = proj / ".gitignore"
    godot_ignores = [
        ".godot/", "*.import", "*.uid", ".mono/", "data_*/",
        "export_presets.cfg", "builds/", "build/", "*.exe", "*.pck", "*.apk",
    ]
    common_ignores = [
        ".env", ".venv/", "venv/", "__pycache__/", ".backups/",
        "logs/", "reports/", "tasks.txt", "PROJECT_CONTEXT.txt",
        "*.zip", "*.bak", "*.db", "*.jar", "node_modules/", "dist/",
        ".gradle/", "target/", "out/", "run.log",
    ]
    required = common_ignores + (godot_ignores if (proj / "project.godot").exists() else [])
    existing = gi.read_text("utf-8", errors="ignore").splitlines() if gi.exists() else []
    merged = list(existing)
    for item in required:
        if item not in merged:
            merged.append(item)
    gi.write_text("\n".join(merged).strip() + "\n", encoding="utf-8")

    if (proj / ".git").exists():
        subprocess.run(["git", "rm", "-r", "--cached", "."], cwd=proj, capture_output=True)
    return f"🧹 [{proj.name}] .gitignore обновлён и кэш Git очищен (история сохранена)."
