import re, shutil, time
from pathlib import Path
from browser_driver import u32, is_failsafe, read_browser_page, send_message
from validator import clean_markdown, validate_code

PROJECT_DIR = Path(r"C:\Projects\my_bot")  # <-- Папка, куда автопилот сложит готовый проект
MAX_LINES = 150
BLOCK_RE = re.compile(r"===\s*(CREATE|UPDATE|DELETE):\s*([^|\n]+?)\s*===\s*\n(.*?)\n===\s*END\s*===", re.DOTALL)


def export_study_doc() -> None:
    """Собирает весь готовый проект в один удобный текстовый файл study_code.txt для чтения и изучения."""
    blocks = []
    for f in sorted(PROJECT_DIR.rglob("*")):
        if f.is_file() and f.suffix in {".py", ".gd", ".html", ".js", ".json"} and f.name != "study_code.txt":
            rel = f.relative_to(PROJECT_DIR).as_posix()
            blocks.append(f"{'='*40}\nФАЙЛ: {rel}\n{'='*40}\n{f.read_text('utf-8', errors='ignore')}")
    (PROJECT_DIR / "study_code.txt").write_text("\n\n".join(blocks), encoding="utf-8")


def apply_block(act: str, rel: str, code: str) -> tuple[bool, str]:
    tgt = PROJECT_DIR / rel.strip()
    if act == "DELETE":
        if tgt.exists(): tgt.unlink()
        return True, f"🗑️ Удален: {rel}"

    clean = clean_markdown(code)
    ok, err = validate_code(rel.strip(), clean, MAX_LINES)
    if not ok: return False, err

    tgt.parent.mkdir(parents=True, exist_ok=True)
    if tgt.exists(): shutil.copy2(tgt, tgt.with_suffix(tgt.suffix + ".bak"))
    tgt.write_text(clean + "\n", encoding="utf-8")
    export_study_doc()
    return True, f"✅ Сохранен: {rel}"


def run_autopilot() -> None:
    PROJECT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"🚀 АВТОПИЛОТ ГОТОВ! Папка проекта: {PROJECT_DIR}")
    print("1. Открой окно браузера с этим чатом.")
    print("2. Нажми Enter здесь, а потом кликни в окно браузера (у тебя 4 секунды).")
    print("🛑 Аварийная остановка в любой момент: уведи мышку в левый верхний угол экрана!")
    input("\n👉 Нажми Enter для старта...")
    time.sleep(4)

    hwnd = u32.GetForegroundWindow()
    processed_hashes = set()
    last_text, stable_ticks = "", 0

    while True:
        if is_failsafe():
            print("🛑 Сработала аварийная остановка (угол экрана). Выход.")
            break

        time.sleep(1.5)
        page = read_browser_page(hwnd)
        if not page: continue

        # Ждем, пока нейросеть закончит печатать ответ (текст страницы перестал меняться 2 замера подряд)
        if page != last_text:
            last_text, stable_ticks = page, 0
            continue
        stable_ticks += 1
        if stable_ticks < 2: continue

        # Берем самый последний блок кода на странице
        matches = BLOCK_RE.findall(page)
        if not matches:
            # Проверяем, не оборвался ли ответ на середине файла
            if "=== CREATE:" in page.split("Задача:")[-1] and page.count("=== CREATE:") > page.count("=== END ==="):
                sig = hash(page[-200:])
                if sig not in processed_hashes:
                    processed_hashes.add(sig)
                    send_message(hwnd, f"Код оборвался до === END ===! Вынеси часть логики в новый файл (до {MAX_LINES} строк) и пришли заново.")
            continue

        act, rel, code = matches[-1]
        sig = hash((act, rel.strip(), code.strip()))
        if sig in processed_hashes: continue
        processed_hashes.add(sig)

        ok, msg = apply_block(act, rel, code)
        print(msg)
        if not ok:
            send_message(hwnd, msg)
        elif "=== NEXT: дальше ===" in page[page.rfind(code):]:
            send_message(hwnd, f"дальше (строго 1 файл до {MAX_LINES} строк! В конце напиши === NEXT: дальше === или === DONE ===)")
        elif "=== DONE ===" in page[page.rfind(code):]:
            print(f"🎉 ВСЁ ГОТОВО! Весь код также собран для изучения в: {PROJECT_DIR / 'study_code.txt'}")
            break


if __name__ == "__main__":
    run_autopilot()
