from pathlib import Path
import re

root = Path(r"C:\Projects\Hunterjob")
for py in sorted(root.rglob("*.py")):
    txt = py.read_text("utf-8", errors="ignore")
    orig = txt
    if "api.hh.ru" in txt and "User-Agent" not in txt:
        txt = txt.replace(
            "urllib.request.urlopen(",
            "urllib.request.urlopen(urllib.request.Request(" if "Request(" not in txt else "urllib.request.urlopen("
        )
    if "fl.ru" in txt.lower() and "_create_unverified_context" not in txt:
        if "import ssl" not in txt:
            txt = "import ssl\n" + txt
        txt = re.sub(
            r"urllib\.request\.urlopen\(([^,()]+)\)",
            r"urllib.request.urlopen(\1, context=ssl._create_unverified_context())",
            txt,
        )
    if "https://habr.com" in txt.lower() and "re.sub" not in txt:
        txt = txt.replace(
            "ET.fromstring(",
            "ET.fromstring(re.sub(r'&(?!amp;|lt;|gt;|quot;|apos;|#)', '&amp;', ",
        )
    if txt != orig:
        py.write_text(txt, encoding="utf-8")
        print("PATCHED:", py.name)
