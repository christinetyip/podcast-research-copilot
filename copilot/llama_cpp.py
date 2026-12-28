"""Connect to a user-managed llama-server on IPv4 loopback."""

import json
import os
from http.client import HTTPConnection, HTTPException
from pathlib import Path

PORT = "FLINT_LLAMA_PORT"
KEY_FILE = "FLINT_LLAMA_KEY_FILE"


def settings():
    """Only these non-secret settings may be written to the Chrome wrapper."""
    value = os.environ.get(PORT, "8080")
    if not value.isascii() or not value.isdecimal() or not 1 <= int(value) <= 65535:
        raise ValueError(f"{PORT} must be a port number from 1 to 65535.")
    config = {PORT: str(int(value))}
    if KEY_FILE in os.environ:
        path = Path(os.environ[KEY_FILE])
        if not path.is_absolute() or not path.is_file():
            raise ValueError(f"{KEY_FILE} must be an absolute path to a key file.")
        config[KEY_FILE] = str(path)
    return config


class Client:
    """The host serializes requests. Never start, stop or reconfigure the server."""

    def __init__(self):
        config = settings()
        self.port = int(config[PORT])
        self.key_file = config.get(KEY_FILE)

    def _request(self, path, payload=None):
        headers = {"Content-Type": "application/json"}
        if self.key_file:
            try:
                key = Path(self.key_file).read_text(encoding="ascii").strip()
            except (OSError, UnicodeError):
                raise ValueError("Cannot read the llama.cpp key file.") from None
            if not key or not key.isprintable() or " " in key:
                raise ValueError("Expected one API key in the llama.cpp key file.")
            headers["Authorization"] = "Bearer " + key

        # No proxy discovery, redirects, automatic retries or response-body logging.
        conn = HTTPConnection(
            "127.0.0.1", self.port, timeout=5 if payload is None else 45
        )
        try:
            body = None if payload is None else json.dumps(payload).encode()
            conn.request("GET" if body is None else "POST", path, body, headers)
            response = conn.getresponse()
            if response.status in (408, 429, 500, 502, 503, 504):
                raise ConnectionError(
                    f"llama-server temporarily unavailable (HTTP {response.status})."
                )
            if response.status != 200:
                raise ValueError(
                    f"llama-server returned HTTP {response.status}. Check the server and key file."
                )
            raw = response.read(2_000_001)
        finally:
            conn.close()
        if len(raw) > 2_000_000:
            raise ValueError("Unexpectedly large llama-server response.")
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeError):
            raise ValueError("Expected JSON from llama-server.") from None
        if not isinstance(result, dict):
            raise ValueError("Unexpected llama-server response.")
        return result

    def complete(self, messages, *, temperature, max_tokens, response_format):
        # A different server may have taken over this port between requests.
        models = self._request("/v1/models").get("data")
        if not isinstance(models, list) or not any(
            isinstance(m, dict) and m.get("id") == "flint" for m in models
        ):
            raise ValueError("Expected a Flint 1.1 server started with --alias flint.")
        result = self._request(
            "/v1/chat/completions",
            dict(
                model="flint",
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                stream=False,
            ),
        )
        try:
            choice = result["choices"][0]
            text = choice["message"]["content"]
            finished = choice["finish_reason"] == "stop"
        except (KeyError, IndexError, TypeError):
            raise ValueError("Missing completion from llama-server.") from None
        if not finished or not isinstance(text, str) or not text.strip():
            raise ValueError(
                "Empty or incomplete answer. Check the context and reasoning budget."
            )
        return result


def check():
    """Exercise the actual editorial request and validator without opening an archive."""
    from copilot.editorial import extract

    inputs = Path(__file__).resolve().parents[1] / "evaluations" / "hover-inputs.json"
    post = json.loads(inputs.read_text(encoding="utf-8"))[1]
    proposal = extract(Client(), post, [])
    print("Validated a live response to a synthetic post.")
    print("Decision:", proposal["action"])
    if proposal["question"]:
        print("Question:", proposal["question"])


if __name__ == "__main__":
    try:
        check()
    except (OSError, HTTPException):
        raise SystemExit(
            "Cannot reach llama-server. Check the local port, server or tunnel."
        ) from None
    except (ValueError, RuntimeError) as error:
        raise SystemExit(f"Live check failed: {error}") from None
