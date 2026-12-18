import os
import json
import logging
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

import multi_radar
import github_radar
import pitch_gen
import ui_html

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

STATE_FILE = os.getenv("LEADS_OUTPUT", "leads_output.json")


def load_leads() -> list[dict]:
    if not os.path.exists(STATE_FILE):
        return []
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_leads(leads: list[dict]) -> None:
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(leads, f, ensure_ascii=False, indent=2)


class RadarHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict | list, status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, html_text: str) -> None:
        raw = html_text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_html(ui_html.render_page())
            return
        if parsed.path == "/api/leads":
            self._send_json({"leads": load_leads()})
            return
        if parsed.path == "/api/scan":
            qs = parse_qs(parsed.query)
            mode = qs.get("mode", ["startups"])[0]
            if mode == "github":
                leads = github_radar.scan_github()
            else:
                leads = multi_radar.run_full_scan(use_github=False)
            save_leads(leads)
            self._send_json({"mode": mode, "count": len(leads), "leads": leads})
            return
        self._send_json({"error": "Not found"}, 404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/pitch":
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8", errors="replace")
            data = json.loads(body) if body else {}
            pitch = pitch_gen.generate_pitch(data)
            self._send_json({"pitch": pitch})
            return
        self._send_json({"error": "Not found"}, 404)


def main() -> None:
    port = int(os.getenv("PORT", "8080"))
    server = HTTPServer(("0.0.0.0", port), RadarHandler)
    logging.info(f"Lead Radar running on http://127.0.0.1:{port} (default mode: startups & indie jobs)")
    server.serve_forever()


if __name__ == "__main__":
    main()
