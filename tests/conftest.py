import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

FAKE_KEY = "sk-test-FAKEKEY-0123456789abcdef"


class Mock:
    """Local stand-in for the Jev endpoint. `fn(req_json, n_call, headers)` -> (status, payload, extra_headers)."""

    def __init__(self, fn):
        self.fn = fn
        self.calls = 0
        self.requests = []
        self.lock = threading.Lock()
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(n))
                with outer.lock:
                    outer.calls += 1
                    k = outer.calls
                    outer.requests.append((body, dict(self.headers)))
                status, payload, extra = outer.fn(body, k, dict(self.headers))
                raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                for hk, hv in (extra or {}).items():
                    self.send_header(hk, hv)
                self.end_headers()
                self.wfile.write(raw)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1/systemone"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def ok_response(body, p):
    name = next(iter(body["questions"]))
    return {"model": "jev-1.14.0", "answers": {name: {"type": "noul", "noul": p}},
            "usage": {"input_tokens": 12, "output_tokens": 0}}


def p_from_text(text):
    """Deterministic fake model: 'fraud' text scores high."""
    return 0.9 if "fraud" in text else 0.05


@pytest.fixture
def mock_factory():
    made = []

    def make(fn):
        m = Mock(fn)
        made.append(m)
        return m

    yield make
    for m in made:
        m.close()


@pytest.fixture(autouse=True)
def ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("JUDGMENT_CALIBRATE_LEDGER", str(tmp_path / "ledger.jsonl"))
    monkeypatch.setenv("TYPESAFE_API_KEY", FAKE_KEY)
    return tmp_path / "ledger.jsonl"
