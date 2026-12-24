"""Serve the Project B page. Measurement numbers come from the saved run."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from project_b.web.issues import KINDS, issue_page, load_rows, request_detail

ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"
METRICS = ROOT / "eval" / "metrics.json"
HOST = "127.0.0.1"
PORT = 8766


class QualityHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path in {"/", "/index.html"}:
            self._file(STATIC / "index.html", "text/html; charset=utf-8")
            return
        if path == "/api/metrics":
            if not METRICS.exists():
                self._json(404, {"error": "Run python -m project_b first."})
                return
            self._json(200, json.loads(METRICS.read_text(encoding="utf-8")))
            return
        if path == "/api/issues":
            self._issues(parse_qs(parsed.query))
            return
        if path.startswith("/api/requests/"):
            self._request(unquote(path.removeprefix("/api/requests/")))
            return
        self._json(404, {"error": "Not found"})

    def log_message(self, format: str, *args) -> None:
        return

    def _issues(self, query: dict[str, list[str]]) -> None:
        kind = (query.get("kind") or [""])[0]
        if kind not in KINDS:
            self._json(400, {"error": "Choose a problem from the list."})
            return
        try:
            payload = issue_page(
                kind,
                query=(query.get("q") or [""])[0],
                agency=(query.get("agency") or [""])[0],
                offset=_int((query.get("offset") or ["0"])[0], 0),
                limit=_int((query.get("limit") or ["8"])[0], 8),
            )
        except FileNotFoundError:
            self._json(404, {"error": "The 311 file is not available."})
            return
        self._json(200, payload)

    def _request(self, unique_key: str) -> None:
        if not unique_key.strip():
            self._json(400, {"error": "Enter a request number."})
            return
        try:
            payload = request_detail(unique_key)
        except FileNotFoundError:
            self._json(404, {"error": "The 311 file is not available."})
            return
        if payload is None:
            self._json(404, {"error": "No request has that number."})
            return
        self._json(200, payload)

    def _file(self, path: Path, content_type: str) -> None:
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _int(value: str, fallback: int) -> int:
    try:
        return int(value)
    except ValueError:
        return fallback


def main() -> int:
    threading.Thread(target=load_rows, daemon=True).start()
    server = ThreadingHTTPServer((HOST, PORT), QualityHandler)
    print(f"311 Data Quality Checker: http://{HOST}:{PORT}")
    server.serve_forever()
    return 0
