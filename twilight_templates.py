GITIGNORE_CONTENT = """# Build artifacts
build/
target/
dist/
out/
*.jar

# Gradle & Maven
.gradle/
.mvn/

# IDE
.idea/
*.iml
.vscode/
.settings/
.project
.classpath

# OS
.DS_Store
Thumbs.db
"""

BUILD_ALL_CODE = """import subprocess
import shutil
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
DIST_DIR = ROOT / "dist"

def build_all():
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    plugins = sorted([
        p for p in ROOT.iterdir()
        if p.is_dir() and p.name.startswith("Twilight")
    ])

    if not plugins:
        print("Плагины Twilight* не найдены.")
        return

    print(f"Найдено плагинов для сборки: {len(plugins)}")
    results = []

    for plugin_dir in plugins:
        print(f"\\n=== Сборка {plugin_dir.name} ===")
        gradlew_bat = plugin_dir / "gradlew.bat"
        pom_xml = plugin_dir / "pom.xml"

        if gradlew_bat.exists():
            cmd = [str(gradlew_bat), "build", "--no-daemon"]
        elif (plugin_dir / "build.gradle").exists() or (plugin_dir / "build.gradle.kts").exists():
            cmd = ["gradle", "build", "--no-daemon"]
        elif pom_xml.exists():
            cmd = ["mvn", "clean", "package", "-DskipTests"]
        else:
            print(f"[SKIP] Система сборки не найдена в {plugin_dir.name}")
            results.append((plugin_dir.name, "SKIPPED"))
            continue

        proc = subprocess.run(cmd, cwd=str(plugin_dir), shell=True)
        if proc.returncode != 0:
            print(f"[FAIL] Ошибка сборки {plugin_dir.name}")
            results.append((plugin_dir.name, "FAILED"))
            continue

        jars = []
        libs_dir = plugin_dir / "build" / "libs"
        target_dir = plugin_dir / "target"

        if libs_dir.exists():
            jars.extend([
                j for j in libs_dir.glob("*.jar")
                if not any(s in j.name for s in ("-sources", "-javadoc", "-plain", "original-"))
            ])
        if target_dir.exists():
            jars.extend([
                j for j in target_dir.glob("*.jar")
                if not any(s in j.name for s in ("-sources", "-javadoc", "original-"))
            ])

        if jars:
            for jar in jars:
                shutil.copy2(jar, DIST_DIR / jar.name)
                print(f"[OK] Скопирован артефакт: {jar.name}")
            results.append((plugin_dir.name, "SUCCESS"))
        else:
            print(f"[WARN] JAR-файл не найден после сборки {plugin_dir.name}")
            results.append((plugin_dir.name, "NO_JAR"))

    print("\\n=== ИТОГИ СБОРКИ ===")
    for name, status in results:
        print(f" - {name}: {status}")
    print(f"Готовые плагины сохранены в: {DIST_DIR}")

if __name__ == "__main__":
    build_all()
"""

SERVER_PROPERTIES = """# Minecraft Server Properties (Local Dev)
server-port=25565
online-mode=false
motd=\\u00A76TwilightFox \\u00A77| \\u00A7fLocal Dev Test Server
max-players=20
level-type=minecraft\\:flat
gamemode=creative
difficulty=normal
spawn-protection=0
view-distance=8
simulation-distance=6
enable-command-block=true
"""

START_BAT_CONTENT = r"""@echo off
title TwilightFox PaperMC Test Server
cd /d "%~dp0"

if exist "..\TwilightFox-Plugins\dist\*.jar" (
    echo [SYNC] Копирование свежих сборок из TwilightFox-Plugins\dist...
    copy /Y "..\TwilightFox-Plugins\dist\*.jar" "plugins\" >nul
)

if not exist "paper.jar" (
    echo [ERROR] Файл paper.jar не найден! Поместите ядро PaperMC в эту папку.
    pause
    exit /b 1
)

echo [START] Запуск тестового сервера PaperMC (2G RAM)...
java -Xms1G -Xmx2G -XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 -jar paper.jar --nogui
pause
"""

def render_readme(plugins_meta: list) -> str:
    rows = "\n".join(
        f"| `{m['name']}` | `{m['version']}` | `{m['api_version']}` | {m['description']} |"
        for m in plugins_meta
    )
    if not rows:
        rows = "| — | — | — | Плагины `Twilight*` не обнаружены при генерации |"

    fence = "`" * 3
    return (
        "# TwilightFox-Plugins\n\n"
        "Единый монорепозиторий всех плагинов экосистемы **TwilightFox** для серверов **PaperMC** (Minecraft 1.21+).\n\n"
        f"## Состав пакета ({len(plugins_meta)} модулей)\n\n"
        "| Плагин | Версия | API | Описание |\n"
        "| :--- | :---: | :---: | :--- |\n"
        f"{rows}\n\n"
        "## Сборка всех плагинов\n\n"
        "Для массовой компиляции всех модулей в единую директорию `dist/` выполните:\n\n"
        f"{fence}bash\n"
        "python build_all.py\n"
        f"{fence}\n\n"
        "### Требования к окружению\n"
        "* **Java Development Kit (JDK) 21** или выше\n"
        "* **Python 3.10+**\n"
        "* **Gradle** или **Maven** (поддерживаются встроенные `gradlew.bat` / `pom.xml`)\n\n"
        "## Локальное тестирование\n\n"
        "Собранные `.jar` файлы из папки `dist/` автоматически копируются в "
        "`C:\\Projects\\minecraft_test_server\\plugins` при запуске `start_server.bat`.\n"
    )
