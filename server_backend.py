import json
import os
import shutil
import subprocess
import threading
import urllib.request
from pathlib import Path
from typing import Callable

PROJECTS_ROOT = Path(r"C:\Projects")
SERVER_DIR = PROJECTS_ROOT / "mc_server_launcher" / "server_data"
PLUGINS_DIR = SERVER_DIR / "plugins"
READY_PLUGINS_DIR = PROJECTS_ROOT / "ready_plugins"

SERVER_PROPERTIES = (
    "server-port=25565\n"
    "online-mode=false\n"
    "motd=Local Dev Test Server\n"
    "max-players=20\n"
    "level-type=minecraft\\:flat\n"
    "gamemode=creative\n"
    "difficulty=normal\n"
    "spawn-protection=0\n"
    "view-distance=8\n"
    "simulation-distance=6\n"
    "enable-command-block=true\n"
)


class MinecraftServerManager:
    def __init__(self, on_log: Callable[[str], None]) -> None:
        self.on_log = on_log
        self.proc: subprocess.Popen | None = None
        SERVER_DIR.mkdir(parents=True, exist_ok=True)
        PLUGINS_DIR.mkdir(parents=True, exist_ok=True)

    def ensure_configs(self) -> None:
        (SERVER_DIR / "eula.txt").write_text("eula=true\n", encoding="utf-8")
        prop = SERVER_DIR / "server.properties"
        if not prop.exists():
            prop.write_text(SERVER_PROPERTIES, encoding="utf-8")

    def download_papermc(self) -> bool:
        jar_path = SERVER_DIR / "paper.jar"
        if jar_path.exists():
            self.on_log("✅ Ядро paper.jar уже установлено.\n")
            return True
        api = "https://papermc.io"
        headers = {"User-Agent": "MCServerLauncher/1.0"}
        try:
            self.on_log("🌐 Поиск актуальной сборки PaperMC 1.21+...\n")
            req = urllib.request.Request(api, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode("utf-8"))
            versions = [v for grp in data.get("versions", {}).values() for v in grp]
            for ver in versions:
                rb = urllib.request.Request(f"{api}/versions/{ver}/builds", headers=headers)
                with urllib.request.urlopen(rb, timeout=15) as r:
                    builds = json.loads(r.read().decode("utf-8"))
                if not builds:
                    continue
                stable = [b for b in builds if b.get("channel") == "STABLE"]
                target = stable[0] if stable else builds[0]
                url = target.get("downloads", {}).get("server:default", {}).get("url")
                if not url:
                    continue
                self.on_log(f"⬇️ Загрузка PaperMC {ver} (build #{target.get('id')})...\n")
                rdl = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(rdl, timeout=60) as resp, open(jar_path, "wb") as out:
                    shutil.copyfileobj(resp, out)
                self.on_log("✅ Ядро PaperMC успешно скачано!\n")
                return True
        except Exception as e:
            self.on_log(f"❌ Ошибка загрузки PaperMC: {e}\n")
        return False

    def add_plugins(self, paths: list[str]) -> int:
        added = 0
        for p_str in paths:
            src = Path(p_str)
            if src.exists() and src.suffix.lower() == ".jar":
                shutil.copy2(src, PLUGINS_DIR / src.name)
                self.on_log(f"📦 Добавлен плагин: {src.name}\n")
                added += 1
        return added

    def sync_ready_plugins(self) -> int:
        if not READY_PLUGINS_DIR.exists():
            self.on_log("⚠️ Папка C:\\Projects\\ready_plugins не найдена.\n")
            return 0
        jars = [str(p) for p in READY_PLUGINS_DIR.glob("*.jar")]
        return self.add_plugins(jars)

    def is_running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def start(self, ram_gb: int = 2) -> None:
        if self.is_running():
            self.on_log("⚠️ Сервер уже запущен.\n")
            return
        self.ensure_configs()
        if not self.download_papermc():
            return
        cmd = [
            "java", f"-Xms1G", f"-Xmx{ram_gb}G",
            "-XX:+UseG1GC", "-jar", "paper.jar", "--nogui",
        ]
        self.on_log(f"🚀 Запуск сервера ({ram_gb} ГБ RAM) на localhost:25565...\n")
        self.proc = subprocess.Popen(
            cmd,
            cwd=str(SERVER_DIR),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        threading.Thread(target=self._read_loop, daemon=True).start()

    def _read_loop(self) -> None:
        assert self.proc is not None and self.proc.stdout is not None
        for line in self.proc.stdout:
            self.on_log(line)
        code = self.proc.poll()
        self.on_log(f"⏹ Сервер остановлен (код {code}).\n")

    def send_command(self, cmd: str) -> None:
        if self.is_running() and self.proc and self.proc.stdin:
            self.proc.stdin.write(cmd.strip() + "\n")
            self.proc.stdin.flush()
            self.on_log(f"> {cmd.strip()}\n")

    def stop(self) -> None:
        if self.is_running():
            self.send_command("stop")
