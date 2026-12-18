from pathlib import Path

p = Path(r"C:\Projects\ai_helper\engine.py")
lines = p.read_text("utf-8", errors="ignore").splitlines()
print(f"TOTAL_LINES={len(lines)}")
for idx, ln in enumerate(lines[140:], start=141):
    print(f"{idx}: {ln}")
