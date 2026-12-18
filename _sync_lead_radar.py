from pathlib import Path
import py_compile
import shutil

SRC = Path(r"C:\Projects\ai_helper")
DST = Path(r"C:\Projects\lead_radar")
FILES = ("github_radar.py", "main.py", "storage.py", "ui_html.py")

def main() -> None:
    DST.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        s = SRC / name
        d = DST / name
        if not s.exists():
            raise FileNotFoundError(f"Missing source file: {s}")
        shutil.copy2(s, d)
        py_compile.compile(str(d), doraise=True)
        print(f"OK: {d}")

if __name__ == "__main__":
    main()
