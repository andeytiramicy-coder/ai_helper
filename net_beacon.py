import atexit
import re
import socket
import subprocess
import threading
from pathlib import Path

_STARTED = False
_NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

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
        def _push_link() -> None:
            has_origin = subprocess.run(["git", "remote", "get-url", "origin"], cwd=link_repo, capture_output=True, creationflags=_NO_WIN).returncode == 0
            if has_origin:
                subprocess.run(["git", "add", "url.txt"], cwd=link_repo, capture_output=True, creationflags=_NO_WIN)
                subprocess.run(["git", "commit", "-m", "chore: update tunnel url"], cwd=link_repo, capture_output=True, creationflags=_NO_WIN)
                subprocess.run(["git", "push", "-u", "origin", "HEAD", "--force"], cwd=link_repo, capture_output=True, timeout=20, creationflags=_NO_WIN)
        threading.Thread(target=_push_link, daemon=True).start()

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
        pid_file = proj_dir / "tunnel.pid"
        if pid_file.exists():
            old_pid = pid_file.read_text("utf-8").strip()
            if old_pid.isdigit():
                subprocess.run(["taskkill", "/F", "/PID", old_pid], capture_output=True, creationflags=_NO_WIN)
        log_path = proj_dir / "tunnel.log"
        log_path.write_text("", encoding="utf-8")
        proc = subprocess.Popen(
            [str(exe), "host", "ai-factory"],
            cwd=str(proj_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            encoding="utf-8",
            errors="ignore",
            creationflags=_NO_WIN,
        )
        pid_file.write_text(str(proc.pid), encoding="utf-8")
        atexit.register(proc.terminate)
        if not proc.stdout:
            return
        published = False
        while True:
            line = proc.stdout.readline()
            if not line:
                break
            with open(log_path, "a", encoding="utf-8") as lf:
                lf.write(line)
            if not published:
                m = re.search(r"https://[a-zA-Z0-9.-]+\.devtunnels\.ms(?::\d+)?", line)
                if m:
                    _publish_links(proj_dir, m.group(0) + "/panel", local_url, log_fn)
                    published = True

    threading.Thread(target=_worker, daemon=True).start()
