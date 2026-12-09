import atexit
import re
import socket
import subprocess
import threading
from pathlib import Path

_STARTED = False


def get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def _publish_links(proj_dir: Path, public_url: str, local_url: str, log_fn) -> None:
    pin_file = proj_dir / "session_pin.txt"
    pin = pin_file.read_text("utf-8").strip() if pin_file.exists() else "9517"
    text = f"Public: {public_url}\nLocal Wi-Fi: {local_url}\nPIN: {pin}\n"
    (proj_dir / "mobile_url.txt").write_text(text, encoding="utf-8")
    (proj_dir / "iphone_link.txt").write_text(public_url + "\n", encoding="utf-8")
    log_fn(f"🌐 Телефон: {public_url} | Wi-Fi: {local_url} | PIN: {pin}")

    link_repo = proj_dir / "_link_repo"
    if (link_repo / ".git").exists():
        (link_repo / "url.txt").write_text(text, encoding="utf-8")
        has_origin = subprocess.run(["git", "remote", "get-url", "origin"], cwd=link_repo, capture_output=True).returncode == 0
        if has_origin:
            subprocess.run(["git", "add", "url.txt"], cwd=link_repo, capture_output=True)
            subprocess.run(["git", "commit", "-m", "chore: update tunnel url"], cwd=link_repo, capture_output=True)
            subprocess.run(["git", "push", "-u", "origin", "HEAD", "--force"], cwd=link_repo, capture_output=True, timeout=20)


def start_tunnel_and_publish(proj_dir: Path, log_fn) -> None:
    global _STARTED
    if _STARTED:
        return
    _STARTED = True
    local_url = f"http://{get_local_ip()}:8765/panel"
    _publish_links(proj_dir, "starting...", local_url, log_fn)

    def _worker() -> None:
        exe = proj_dir / "devtunnel.exe"
        if not exe.exists():
            return
        subprocess.run(["taskkill", "/F", "/IM", "devtunnel.exe"], capture_output=True)
        for cmd in ([str(exe), "host", "ai-factory", "-p", "8765"], [str(exe), "host", "-p", "8765", "--allow-anonymous"]):
            proc = subprocess.Popen(
                cmd,
                cwd=str(proj_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="ignore",
            )
            atexit.register(proc.kill)
            if not proc.stdout:
                continue
            found = False
            for line in proc.stdout:
                m = re.search(r"https://[a-zA-Z0-9.-]+\.devtunnels\.ms(?::\d+)?", line)
                if m:
                    _publish_links(proj_dir, m.group(0) + "/panel", local_url, log_fn)
                    found = True
                    break
            if found:
                break
            proc.kill()

    threading.Thread(target=_worker, daemon=True).start()
