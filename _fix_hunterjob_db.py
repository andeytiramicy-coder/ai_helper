from pathlib import Path
import re

db_file = Path(r"C:\Projects\Hunterjob\database.py")
if db_file.exists():
    txt = db_file.read_text("utf-8")
    if "from pathlib import Path" not in txt:
        txt = "from pathlib import Path\n" + txt
    txt = re.sub(
        r'^DB_PATH\s*=.*$',
        'DB_PATH = Path(__file__).resolve().parent / "data" / "hunterjob.db"',
        txt,
        count=1,
        flags=re.MULTILINE,
    )
    txt = txt.replace(
        "sqlite3.connect(DB_PATH)",
        "Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True); conn = sqlite3.connect(DB_PATH, timeout=30)"
    ).replace("conn = Path(DB_PATH)", "Path(DB_PATH)")
    db_file.write_text(txt, encoding="utf-8")
    print("FIXED:", db_file)
