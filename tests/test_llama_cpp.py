"""Exercise the same HTTP and registration paths as Chrome with a loopback fixture."""

import json
import os
import shlex
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

import install
from copilot import inference, llama_cpp


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, data):
        self.server.calls.append((self.path, self.headers.get("Authorization")))
        self.send_response(self.server.status)
        if self.server.status == 307:
            self.send_header("Location", "/redirected")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def do_GET(self):
        self.send({"data": [{"id": self.server.model}]})

    def do_POST(self):
        self.server.payload = json.loads(
            self.rfile.read(int(self.headers["Content-Length"]))
        )
        self.send({"choices": [self.server.choice]})


def run_request(client):
    return inference.complete(
        client, "Summarize", {"post": "Synthetic"}, {"answer": inference.STRING}, 32
    )


class LlamaCpp(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.server.calls = []
        self.server.status = 200
        self.server.model = "flint"
        self.server.choice = dict(
            finish_reason="stop", message=dict(content='{"answer":"ok"}')
        )
        thread = threading.Thread(
            target=self.server.serve_forever, args=(0.01,), daemon=True
        )
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "FLINT_LAUNCHER": "llama.cpp",
                    llama_cpp.PORT: str(self.server.server_port),
                },
            )
        )
        os.environ.pop(llama_cpp.KEY_FILE, None)

    def test_live_contract(self):
        with inference.session() as client:
            self.assertEqual(run_request(client), {"answer": "ok"})
        self.assertEqual(
            self.server.calls, [("/v1/models", None), ("/v1/chat/completions", None)]
        )
        payload = self.server.payload
        self.assertEqual(
            (payload["model"], payload["max_tokens"], payload["temperature"]),
            ("flint", 32, 0),
        )
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["response_format"]["schema"]["required"], ["answer"])
        self.assertEqual(
            json.loads(payload["messages"][1]["content"]), {"post": "Synthetic"}
        )

    def test_wrong_model_never_receives_text(self):
        client = llama_cpp.Client()
        run_request(client)
        self.server.calls.clear()
        self.server.model = "another-model"
        with self.assertRaisesRegex(ValueError, "alias"):
            run_request(client)
        self.assertEqual(self.server.calls, [("/v1/models", None)])

    def test_auth_failures_and_redirects_do_not_retry(self):
        for status in (401, 403, 307):
            self.server.status = status
            with self.assertRaisesRegex(ValueError, str(status)):
                run_request(llama_cpp.Client())
        self.assertEqual(self.server.calls, [("/v1/models", None)] * 3)

    def test_outage_resets_session_and_recovers(self):
        engine = inference.Engine()
        self.addCleanup(engine.release, True)
        self.server.status = 503
        with self.assertRaises(inference.RuntimeUnavailable):
            engine.use(run_request)
        self.assertIsNone(engine.client)
        self.server.status = 200
        self.assertEqual(engine.use(run_request), {"answer": "ok"})

    def test_incomplete_or_invalid_reply_is_rejected(self):
        for reason, text in [("length", "{}"), ("stop", ""), ("stop", "invalid")]:
            self.server.choice = dict(finish_reason=reason, message=dict(content=text))
            with self.assertRaises(ValueError):
                run_request(llama_cpp.Client())

    def test_key_file_and_registration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            key = root / "test key"
            key.write_text("synthetic-value\n")
            os.environ[llama_cpp.KEY_FILE] = str(key)
            install.register(root / "manifests", root / "profile")
            wrapper = (root / "profile/chrome-bridge").read_text()
            self.assertNotIn("synthetic-value", wrapper)
            self.assertIn("export FLINT_LAUNCHER=llama.cpp", wrapper)
            for name in (llama_cpp.KEY_FILE, llama_cpp.PORT):
                self.assertIn(f"export {name}={shlex.quote(os.environ[name])}", wrapper)
            run_request(llama_cpp.Client())
            self.assertEqual(
                [auth for _, auth in self.server.calls], ["Bearer synthetic-value"] * 2
            )
            key.write_text("one\ntwo")
            with self.assertRaisesRegex(ValueError, "one API key"):
                run_request(llama_cpp.Client())

    def test_endpoint_is_only_a_local_port(self):
        for bad in ("0", "65536", "127.0.0.1:8080", "https://example.com", ""):
            os.environ[llama_cpp.PORT] = bad
            with self.assertRaisesRegex(ValueError, "port number"):
                llama_cpp.Client()
        self.assertFalse(self.server.calls)
