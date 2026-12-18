from pathlib import Path

p = Path(r"C:\Projects\ai_helper\engine.py")
lines = p.read_text("utf-8", errors="ignore").splitlines()
for idx, ln in enumerate(lines, start=1):
    if 160 <= idx <= 220 or 260 <= idx <= 420:
        print(f"{idx}: {ln}")
