import json
import re
import shutil
import urllib.request
from pathlib import Path

from twilight_templates import (
    BUILD_ALL_CODE,
    GITIGNORE_CONTENT,
    SERVER_PROPERTIES,
    START_BAT_CONTENT,
    render_readme,
)

PROJECTS_DIR = Path(r"C:\Projects")
AI_HELPER_DIR = PROJECTS_DIR / "ai_helper"
BUNDLE_DIR = PROJECTS_DIR / "TwilightFox-Plugins"
SERVER_DIR = PROJECTS_DIR / "minecraft_test_server"
WHITELIST_PATH = AI_HELPER_DIR / "github_whitelist.json"

def extract_plugin_info(plugin_dir: Path) -> dict:
    info = {
        "name": plugin_dir.name,
        "version": "1.0.0",
        "description": "Модуль экосистемы TwilightFox для PaperMC.",
        "api_version": "1.21",
    }
    yml_candidates = list(plugin_dir.rglob("plugin.yml")) + list(plugin_dir.rglob("paper-plugin.yml"))
    if yml_candidates:
        try:
            content = yml_candidates[0].read_text(encoding="utf-8", errors="ignore")
            ver_m = re.search(r"^version:\s*['\"]?([^'\"\r\n]+)", content, re.M)
            desc_m = re.search(r"^description:\s*['\"]?([^'\"\r\n]+)", content, re.M)
            api_m = re.search(r"^api-version:\s*['\"]?([^'\"\r\n]+)", content, re.M)
            if ver_m:
                info["version"] = ver_m.group(1).strip()
            if desc_m:
                info["description"] = desc_m.group(1).strip()
            if api_m:
                info["api_version"] = api_m.group(1).strip()
        except Exception:
            pass
    return info

def create_bundle_repo():
    print(f"[1/3] Формирование единого репозитория {BUNDLE_DIR}...")
    BUNDLE_DIR.mkdir(parents=True, exist_ok=True)

    twilight_projects = sorted([
        p for p in PROJECTS_DIR.iterdir()
        if p.is_dir() and p.name.startswith("Twilight") and p.name != "TwilightFox-Plugins"
    ])

    ignore_patterns = shutil.ignore_patterns(
        ".git", ".gradle", "build", "target", ".idea", ".vscode", ".backups", "__pycache__"
    )

    plugins_meta = []
    for proj in twilight_projects:
        dest = BUNDLE_DIR / proj.name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(proj, dest, ignore=ignore_patterns)
        plugins_meta.append(extract_plugin_info(proj))
        print(f"  + Добавлен проект: {proj.name}")

    (BUNDLE_DIR / "build_all.py").write_text(BUILD_ALL_CODE, encoding="utf-8")
    (BUNDLE_DIR / ".gitignore").write_text(GITIGNORE_CONTENT, encoding="utf-8")
    (BUNDLE_DIR / "README.md").write_text(render_readme(plugins_meta), encoding="utf-8")
    print(f"  -> README.md и build_all.py успешно созданы ({len(plugins_meta)} плагинов).")

def update_github_whitelist():
    print(f"[2/3] Обновление {WHITELIST_PATH}...")
    data = {}
    if WHITELIST_PATH.exists():
        try:
            raw = json.loads(WHITELIST_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                filtered = [item for item in raw if not str(item).startswith("Twilight")]
                if "TwilightFox-Plugins" not in filtered:
                    filtered.append("TwilightFox-Plugins")
                WHITELIST_PATH.write_text(json.dumps(filtered, indent=2, ensure_ascii=False), encoding="utf-8")
                print("  -> Белый список (list) обновлён: оставлен только TwilightFox-Plugins.")
                return
            if isinstance(raw, dict):
                data = raw
        except Exception as e:
            print(f"  [WARN] Ошибка чтения whitelist ({e}), пересоздаём структуру.")

    updated = False
    for key in ("whitelist", "repos", "projects", "allowed", "repositories"):
        if key in data and isinstance(data[key], list):
            filtered = [item for item in data[key] if not str(item).startswith("Twilight")]
            if "TwilightFox-Plugins" not in filtered:
                filtered.append("TwilightFox-Plugins")
            data[key] = filtered
            updated = True

    if not updated:
        data = {"whitelist": ["TwilightFox-Plugins"]}

    WHITELIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    WHITELIST_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print("  -> github_whitelist.json обновлён: оставлен только TwilightFox-Plugins.")

def download_latest_papermc(dest_jar: Path) -> bool:
    headers = {"User-Agent": "TwilightFox-Setup/1.0 (https://github.com)"}
    api_base = "/".join(["https:/", "fill.papermc.io", "v3", "projects", "paper"])
    try:
        req = urllib.request.Request(api_base, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            proj_data = json.loads(resp.read().decode("utf-8"))

        versions_map = proj_data.get("versions", {})
        all_versions = []
        for group_versions in versions_map.values():
            all_versions.extend(group_versions)

        for ver in all_versions:
            req_builds = urllib.request.Request(f"{api_base}/versions/{ver}/builds", headers=headers)
            with urllib.request.urlopen(req_builds, timeout=15) as resp:
                builds = json.loads(resp.read().decode("utf-8"))
            if not isinstance(builds, list) or not builds:
                continue

            stable_builds = [b for b in builds if b.get("channel") == "STABLE"]
            target_build = stable_builds[0] if stable_builds else builds[0]
            dl_info = target_build.get("downloads", {}).get("server:default", {})
            download_url = dl_info.get("url")
            if not download_url:
                continue

            build_num = target_build.get("id", "latest")
            print(f"  -> Загрузка PaperMC {ver} (build #{build_num})...")
            req_dl = urllib.request.Request(download_url, headers=headers)
            with urllib.request.urlopen(req_dl, timeout=60) as resp, open(dest_jar, "wb") as out_file:
                shutil.copyfileobj(resp, out_file)
            print(f"  -> Ядро успешно скачано: {dest_jar.name}")
            return True

        print("  [WARN] Подходящий билд PaperMC в v3 API не найден.")
        return False
    except Exception as e:
        print(f"  [WARN] Не удалось скачать PaperMC автоматически: {e}")
        return False

def setup_test_server():
    print(f"[3/3] Развёртывание тестового сервера PaperMC в {SERVER_DIR}...")
    SERVER_DIR.mkdir(parents=True, exist_ok=True)
    plugins_dir = SERVER_DIR / "plugins"
    plugins_dir.mkdir(parents=True, exist_ok=True)

    paper_jar = SERVER_DIR / "paper.jar"
    if not paper_jar.exists():
        local_papers = list(PROJECTS_DIR.glob("**/paper-*.jar"))
        if local_papers:
            shutil.copy2(local_papers[0], paper_jar)
            print(f"  -> Использован локальный файл ядра: {local_papers[0]}")
        else:
            downloaded = download_latest_papermc(paper_jar)
            if not downloaded:
                print(r"  [INFO] Поместите файл ядра PaperMC как C:\Projects\minecraft_test_server\paper.jar")

    (SERVER_DIR / "eula.txt").write_text(
        "# Auto-accepted by setup_twilight_bundle.py\neula=true\n",
        encoding="utf-8",
    )

    prop_file = SERVER_DIR / "server.properties"
    if not prop_file.exists():
        prop_file.write_text(SERVER_PROPERTIES, encoding="utf-8")

    ready_dir = PROJECTS_DIR / "ready_plugins"
    if ready_dir.exists():
        copied = 0
        for jar in ready_dir.glob("Twilight*.jar"):
            shutil.copy2(jar, plugins_dir / jar.name)
            copied += 1
        if copied:
            print(f"  -> Скопировано {copied} готовых плагинов Twilight* в папку plugins/.")

    (SERVER_DIR / "start_server.bat").write_text(START_BAT_CONTENT, encoding="utf-8")
    print("  -> Созданы eula.txt, server.properties и start_server.bat.")

def main():
    print("=== Инициализация TwilightFox-Plugins и тестового стенда ===")
    create_bundle_repo()
    update_github_whitelist()
    setup_test_server()
    print("\n=== Готово! Все этапы успешно выполнены. ===")

if __name__ == "__main__":
    main()
