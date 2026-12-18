from pathlib import Path

ROOT = Path(r"C:\Projects\ai_helper")
JUNK = (
    "_read_engine_mid.py",
    "_read_engine_tail.py",
    "_sync_lead_radar.py",
    "github_radar.py",
    "main.py",
    "multi_radar.py",
    "site_enricher.py",
    "storage.py",
    "ui_html.py",
)

def main() -> None:
    for name in JUNK:
        p = ROOT / name
        if p.exists():
            p.unlink()
            print(f"REMOVED: {p}")

if __name__ == "__main__":
    main()
