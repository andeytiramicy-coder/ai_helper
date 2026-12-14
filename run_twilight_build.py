import shutil
import subprocess
import sys
from pathlib import Path

HELPER_DIR = Path(__file__).resolve().parent
PROJECTS_DIR = Path(r"C:\Projects")
BUNDLE_DIR = PROJECTS_DIR / "TwilightFox-Plugins"
SERVER_PLUGINS_DIR = PROJECTS_DIR / "minecraft_test_server" / "plugins"
READY_PLUGINS_DIR = PROJECTS_DIR / "ready_plugins"


def run_step(title: str, script_path: Path, cwd: Path) -> bool:
    print(f"\n=== {title} ===")
    if not script_path.exists():
        print(f"[ERROR] Скрипт не найден: {script_path}")
        return False

    proc = subprocess.run([sys.executable, str(script_path)], cwd=str(cwd))
    if proc.returncode != 0:
        print(f"[FAIL] {script_path.name} завершился с кодом {proc.returncode}")
        return False
    return True


def sync_built_jars() -> None:
    dist_dir = BUNDLE_DIR / "dist"
    if not dist_dir.exists():
        return

    jars = list(dist_dir.glob("*.jar"))
    if not jars:
        print("[WARN] В папке dist/ не найдено собранных .jar файлов.")
        return

    SERVER_PLUGINS_DIR.mkdir(parents=True, exist_ok=True)
    READY_PLUGINS_DIR.mkdir(parents=True, exist_ok=True)

    for jar in jars:
        shutil.copy2(jar, SERVER_PLUGINS_DIR / jar.name)
        shutil.copy2(jar, READY_PLUGINS_DIR / jar.name)

    print(f"[OK] Синхронизировано {len(jars)} плагинов в plugins/ сервера и ready_plugins/.")


def main() -> int:
    setup_script = HELPER_DIR / "setup_twilight_bundle.py"
    if not run_step("Этап 1: Обновление бандла и загрузка ядра PaperMC", setup_script, HELPER_DIR):
        return 1

    build_script = BUNDLE_DIR / "build_all.py"
    if not run_step("Этап 2: Компиляция всех 10 плагинов Twilight*", build_script, BUNDLE_DIR):
        return 1

    sync_built_jars()
    print("\n=== Сборка и подготовка тестового стенда полностью завершены! ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
