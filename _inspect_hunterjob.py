from pathlib import Path

root = Path(r"C:\Projects\Hunterjob")
out = []
for rel in ("app.py", "static/index.html", "static/mini.js"):
    f = root / rel
    if f.exists():
        out.append(f"=== {rel} ===\n" + f.read_text("utf-8", errors="ignore"))
Path(r"C:\Projects\ai_helper\hunterjob_dump.txt").write_text("\n\n".join(out), encoding="utf-8")
print("DUMP_OK")
