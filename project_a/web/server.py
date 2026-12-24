"""Serve the local tax page. The page never computes tax itself."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from project_a.parser.pipeline import parse_description

STATIC = Path(__file__).resolve().parent / "static"
HOST = "127.0.0.1"
PORT = 8765


class TaxHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in {"/", "/index.html"}:
            self._file(STATIC / "index.html", "text/html; charset=utf-8")
            return
        self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != "/api/parse":
            self._json(404, {"error": "Not found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            text = str(payload.get("text", "")).strip()
            if not text:
                self._json(400, {"error": "Describe the salary year in a sentence."})
                return
            result = parse_description(text, use_llm=bool(payload.get("use_llm")))
            self._json(200, result)
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json(400, {"error": "The request was not valid JSON."})
        except Exception as exc:  # The page should show the failure, not a blank screen.
            self._json(500, {"error": str(exc)})

    def log_message(self, format: str, *args) -> None:
        return

    def _file(self, path: Path, content_type: str) -> None:
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> int:
    server = ThreadingHTTPServer((HOST, PORT), TaxHandler)
    print(f"Salaried Income Tax Calculator: http://{HOST}:{PORT}")
    server.serve_forever()
    return 0
