import re
import shutil
import subprocess
from pathlib import Path

PROJECT_DIR = Path(r"C:\Projects\Swordtest")
IGNORE_DIRS = {".godot", ".git", "_backups", ".backup"}


def get_clipboard() -> str:
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    return res.stdout or ""


def set_clipboard(text: str) -> None:
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", "$input | Set-Clipboard"],
        input=text,
        text=True,
        encoding="utf-8",
    )


def apply_protocol() -> None:
    raw = get_clipboard()
    pattern = re.compile(
        r"===\s*(CREATE|UPDATE|DELETE):\s*([^|\n]+?)(?:\s*\|\s*(.+?))?\s*===\s*\n(.*?)\n===\s*END\s*===",
        re.DOTALL,
    )
    matches = pattern.findall(raw)
    next_match = re.search(r"===\s*NEXT:\s*(.+?)\s*===", raw)

    if not matches:
        print("⚠️ В буфере не найдена кодировка '=== CREATE / UPDATE / DELETE: файл ==='.")
        return

    logs = []
    for action, rel_path, desc, code in matches:
        target = PROJECT_DIR / rel_path.strip()
        note = f" ({desc.strip()})" if desc.strip() else ""

        if action == "DELETE":
            if target.exists():
                shutil.copy2(target, target.with_suffix(target.suffix + ".bak"))
                target.unlink()
                logs.append(f"🗑️ DELETE: {rel_path.strip()}{note}")
            else:
                logs.append(f"⚠️ Не найден: {rel_path.strip()}")
            continue

        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.copy2(target, target.with_suffix(target.suffix + ".bak"))

        clean_code = re.sub(r"^```[a-zA-Z]*\n|```$", "", code.strip()).strip() + "\n"
        target.write_text(clean_code, encoding="utf-8")
        icon = "🆕" if action == "CREATE" else "✏️"
        logs.append(f"{icon} {action}: {rel_path.strip()}{note}")

    summary = "\n".join(logs)
    print("\n" + summary)

    report = f"Отчёт bridge.py:\n{summary}"
    if next_match:
        step = next_match.group(1).strip()
        print(f"\n➡️ Дальше: {step}")
        report += f"\nСледующий шаг: {step}"

    set_clipboard(report)
    print("📋 Отчёт скопирован в буфер — жми Ctrl+V в чат!")


def export_gd_files() -> None:
    blocks = []
    for gd_file in sorted(PROJECT_DIR.rglob("*.gd")):
        if any(part in IGNORE_DIRS for part in gd_file.parts):
            continue
        rel = gd_file.relative_to(PROJECT_DIR).as_posix()
        blocks.append(f"=== READ: {rel} ===\n{gd_file.read_text(encoding='utf-8')}\n=== END ===")

    if not blocks:
        print(f"⚠️ В папке {PROJECT_DIR} не найдено ни одного .gd файла!")
        return

    full_text = "Текущие скрипты игры:\n\n" + "\n\n".join(blocks)
    set_clipboard(full_text)
    print(f"📋 Скопировал {len(blocks)} файлов в буфер — жми Ctrl+V в чат!")


def main() -> None:
    print(f"🔗 Мост запущен для: {PROJECT_DIR}")
    print("Команды:\n  [Enter] — применить код из буфера\n  read    — собрать все .gd файлы игры в буфер\n  exit    — выход")
    while True:
        cmd = input("\n👉 Действие [Enter / read / exit]: ").strip().lower()
        if cmd == "exit":
            break
        elif cmd == "read":
            export_gd_files()
        else:
            apply_protocol()


if __name__ == "__main__":
    main()
