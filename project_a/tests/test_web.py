import json
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from project_a.web.server import TaxHandler


def _serve():
    server = ThreadingHTTPServer(("127.0.0.1", 0), TaxHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _request(server, method: str, path: str, body: dict | None = None):
    conn = HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
    payload = None if body is None else json.dumps(body)
    headers = {} if body is None else {"Content-Type": "application/json"}
    conn.request(method, path, body=payload, headers=headers)
    response = conn.getresponse()
    raw = response.read()
    conn.close()
    if response.getheader("Content-Type", "").startswith("application/json"):
        return response.status, json.loads(raw.decode("utf-8"))
    return response.status, raw.decode("utf-8")


def test_home_page_loads():
    server = _serve()
    try:
        status, body = _request(server, "GET", "/")
        assert status == 200
        assert "Salaried Income Tax Calculator" in body
    finally:
        server.shutdown()


def test_parse_api_computes_a_complete_sentence():
    server = _serve()
    try:
        status, body = _request(
            server,
            "POST",
            "/api/parse",
            {"text": "I am 32, resident, salary 12 lakh, no rent, no deductions."},
        )
        assert status == 200
        assert body["action"] == "compute"
        assert body["tax"]["old"]["total_tax"] == 163800
        assert body["tax"]["new"]["total_tax"] == 71500
    finally:
        server.shutdown()


def test_parse_api_asks_when_age_is_missing():
    server = _serve()
    try:
        status, body = _request(server, "POST", "/api/parse", {"text": "I earn 15 lakh."})
        assert status == 200
        assert body["action"] == "clarify"
        assert body["tax"] is None
    finally:
        server.shutdown()
