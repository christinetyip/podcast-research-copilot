# /// script
# requires-python = ">=3.13,<3.14"
# dependencies = ["onnxruntime==1.23.2","tokenizers==0.22.2","pillow==13.0.0"]
# ///
"""Chrome native host. Only an explicit live demo or inference opt-in starts Flint."""

import json
import os
import re
import sqlite3
import struct
import sys
import threading
import time
from pathlib import Path

from copilot import portraits
from copilot.editorial import EchoedSuggestion, validate
from copilot.fixtures import examples
from copilot.inference import Engine, synthesize
from copilot.investigation import Investigations, Stopped
from copilot.preview import Preview
from copilot.store import Store


def extract(*args):
    from copilot.editorial import extract as assess

    return assess(*args)


class Archive:
    def __init__(self, path, demo, engine):
        self.store = Store(path, demo=demo)
        self.engine = engine
        self.encoder = None
        self.ask = Investigations(self.store, self.vector)
        self.preview = Preview(self)
        self.portraits = portraits.Portraits(self.store)
        self.mode = "personal"
        if demo:
            self.data = {p["id"]: p for p in examples()}
            db = self.store.db
            db.execute(
                "CREATE TABLE IF NOT EXISTS scenario (mode TEXT, created INTEGER)"
            )
            state = db.execute("SELECT * FROM scenario").fetchone()
            if state:
                self.mode, self.created = state
            else:
                self.reset("recorded", False)

    def sample(self, pid):
        p = self.data[pid]
        t = self.created - p["age"]
        return dict(
            id=pid,
            handle=p["handle"],
            author=p["author"],
            body=p["body"],
            published=t,
            seen=t,
            bookmarked=p.get("bookmarked", False),
            origin=p["result"]["origin"] if self.mode == "recorded" else "source",
        )

    def seed(self, pid):
        if not self.store.handle(dict(action="get", id=pid)):
            self.store.ingest(
                self.sample(pid),
                self.data[pid]["result"] if self.mode == "recorded" else None,
            )
        return bool(self.store.handle(dict(action="get", id=pid)))

    def reset(self, mode, empty):
        if not self.store.demo or mode not in ("recorded", "live"):
            raise Stopped("Choose a demo replay mode.")
        if mode == "live" and not os.environ.get("FLINT_LAUNCHER"):
            raise Stopped(
                "No live launcher configured. Keep replay mode or register the private launcher."
            )
        for token in list(self.ask.jobs):
            self.ask.cancel(token)
        self.store.reset()
        self.mode, self.created = mode, int(time.time())
        with self.store.db as db:
            db.execute("DELETE FROM scenario")
            db.execute("INSERT INTO scenario VALUES(?,?)", (mode, self.created))
        if not empty:
            for pid in self.data:
                if pid != "1006":
                    self.seed(pid)
        self.store.handle(dict(action="settings", enabled=mode == "live"))
        return True

    def vector(self, text):
        if self.encoder and text:
            return self.encoder.encode(text).tolist()

    def generate(self, question, sources, cancelled):
        return self.engine.use(lambda c: synthesize(c, question, sources), cancelled)

    def dispatch(self, req):
        action = req["action"]
        if action == "valid":
            return self.ask.valid(req["token"])
        if action == "cancel":
            return self.ask.cancel(req["token"])
        if action == "saveAnswer":
            return self.ask.save(req["token"], req["duration"])
        if action == "search" and req.get("q") and not req.get("originalOnly"):
            req = dict(req, vector=self.vector(req["q"]))
        with self.store.lock:
            if not self.store.demo:
                if action == "preview":
                    return self.preview.offer(req["token"], req["post"])
                if action == "cancelPreview":
                    self.preview.cancel(req.get("token"))
                    return True
                if action == "capture":
                    receipt = self.preview.capture(
                        req.get("token"),
                        req["post"],
                        req.get("gestureMs") if req.get("receipt") else None,
                    )
                    if receipt["saved"]:
                        self.portraits.offer(req["post"])
                    return receipt if req.get("receipt") else True
                if action == "portraits":
                    return portraits.read(self.store.db, req["ids"])
                if action in ("delete", "deleteMany", "settings"):
                    self.preview.cancel()
            if self.store.demo:
                if action == "reset":
                    return self.reset(req["mode"], req.get("empty", False))
                if action == "seed":
                    return self.seed(req["id"])
                if action == "settings":
                    raise Stopped("Use demo controls to change the demo mode.")
                if action == "example":
                    if self.mode != "live" or not self.store._prefs()["enabled"]:
                        raise Stopped("Switch to live demo mode first.")
                    body = req.get("body", "").strip()
                    handle = req.get("handle", "").strip().lstrip("@")
                    if not (
                        1 <= len(body) <= 3000
                        and re.fullmatch("[a-zA-Z0-9_]{1,15}", handle)
                    ):
                        raise Stopped(
                            "Use a fictional handle of 1–15 letters, digits or underscores and 1–3,000 characters of text."
                        )
                    pid = str(time.time_ns())
                    self.store.ingest(
                        dict(
                            id=pid,
                            handle=handle,
                            author=handle,
                            body=body,
                            published=int(time.time()),
                            inspected=True,
                        )
                    )
                    return self.store.handle(dict(action="get", id=pid))
                if action == "samples":
                    custom = [
                        dict(row)
                        for row in self.store.db.execute(
                            "SELECT id,handle,author,body,published,seen FROM posts WHERE length(id)>4 ORDER BY id DESC LIMIT 50"
                        )
                    ]
                    return dict(
                        launcherConfigured=bool(os.environ.get("FLINT_LAUNCHER")),
                        posts=custom + [self.sample(k) for k in self.data],
                        mode=self.mode,
                        arrived=[
                            r[0] for r in self.store.db.execute("SELECT id FROM posts")
                        ],
                    )
                if action == "capture":
                    raise Stopped("Use a synthetic demo post.")
            if (
                action == "settings"
                and req.get("enabled")
                and not os.environ.get("FLINT_LAUNCHER")
            ):
                raise Stopped(
                    "Register the private launcher first. You can still use local search."
                )
            if action == "retry":
                return self.store.retry()
            result = self.store.handle(req)
            if action == "removeAnswer":
                self.ask.cancel(req["token"])
            if action == "panel":
                if not self.store.demo:
                    people = result["others"] + (result.get("pitch") or {}).get(
                        "contributors", []
                    )
                    images = portraits.read(self.store.db, [p["id"] for p in people])
                    for person in people:
                        if person["id"] in images:
                            person["thumbnail"] = images[person["id"]]
            if action == "overview":
                result["launcherConfigured"] = bool(os.environ.get("FLINT_LAUNCHER"))
                result["mode"] = self.mode
                result["engine"] = (
                    "Authored replay"
                    if self.mode == "recorded"
                    else "Flint 1.1"
                    if os.environ.get("FLINT_LAUNCHER")
                    else "Launcher not configured"
                )
            return result


def start_workers(archives, engine, done):
    def index():
        try:
            from copilot.encoder import Encoder

            model = Encoder()
        except (ImportError, OSError, ValueError):
            return
        for archive in archives:
            archive.encoder = model
        index_posts(archives, done)

    threading.Thread(target=index, daemon=True).start()
    threading.Thread(target=monitor, args=(archives, engine, done), daemon=True).start()


class Shutdown(Exception):
    """Stop retrying when the native port closes."""


def storage(done, operation, *args):
    """Wait outside the store lock. Never re-run inference for a failed commit."""
    delay = 1
    while not done.is_set():
        try:
            return operation(*args)
        except sqlite3.OperationalError as exc:
            # Never log SQL, post content, filenames or model replies.
            print(
                "Copilot storage retry:",
                getattr(exc, "sqlite_errorname", "SQLITE_ERROR"),
                operation.__name__ if hasattr(operation, "__name__") else "operation",
                file=sys.stderr,
            )
            if done.wait(delay):
                break
            delay = min(30, delay * 2)
    raise Shutdown


def index_posts(archives, done):
    try:
        while not done.is_set():
            for a in archives:
                job = storage(done, a.store.unindexed)
                if job:
                    vector = a.vector(job["body"])
                    storage(done, a.store.add_vector, job, vector)
                    break
            else:
                done.wait(0.35)
    except Shutdown:
        return


def monitor(archives, engine, done):
    """Retry transient outages without holding the store or inference lock."""
    try:
        process_posts(archives, engine, done)
    except Shutdown:
        return


def analyze_saved(client, body, candidates, stale, *, preview_echo=False):
    """One repair for an echoed pitch. Keep the shortlist as a local veto."""
    if not preview_echo:
        try:
            return extract(client, body, candidates)
        except EchoedSuggestion:
            pass
    if stale():
        raise RuntimeError("Retired")
    result = extract(client, body, [])
    return validate(result, body, candidates)


def process_posts(archives, engine, done):
    delay = 2
    while not done.is_set():
        for a in archives:
            storage(done, a.preview.recover)
            job, preview_echo = storage(done, a.preview.claim)
            if not job:
                continue
            try:
                candidates = storage(
                    done, a.store.pitch_candidates, job["body"], job["id"]
                )

                def stale():
                    with a.store.lock:
                        row = a.store._row(job["id"])
                        return (
                            done.is_set()
                            or not row
                            or row["rev"] != job["rev"]
                            or row["status"] != "running"
                        )

                result = engine.use(
                    lambda c: analyze_saved(
                        c, job["body"], candidates, stale, preview_echo=preview_echo
                    ),
                    stale,
                )
                storage(done, a.store.finish, job, result)
                delay = 2
            except (ConnectionError, TimeoutError, sqlite3.OperationalError):
                # The last revision check runs inside Engine.use. Yield the
                # slot before waiting if even this read was interrupted.
                if storage(done, a.store.defer, job):
                    done.wait(delay)
                    delay = min(60, delay * 2)
            except Shutdown:
                raise
            except Exception:
                storage(done, a.store.fail, job, "Unavailable")
                done.wait(1)
            break
        else:
            engine.release()
            if not any(
                storage(done, a.preview.run, done) for a in archives if not a.store.demo
            ):
                done.wait(0.06)


def main():
    os.umask(0o077)
    home = Path(os.environ["PODCAST_HOME"])
    done = threading.Event()
    engine = Engine()
    archives = {
        d: Archive(home / ("demo.sqlite" if d else "archive.sqlite"), d, engine)
        for d in (False, True)
    }
    writer = threading.Lock()

    def send(seq, **payload):
        raw = json.dumps(dict(seq=seq, **payload), ensure_ascii=False).encode()
        if len(raw) > 1000000:
            raw = json.dumps(
                dict(
                    seq=seq, error="Too much evidence. Narrow your selection and retry."
                )
            ).encode()
        with writer:
            sys.stdout.buffer.write(struct.pack("=I", len(raw)) + raw)
            sys.stdout.buffer.flush()

    def reply(seq, fn):
        try:
            send(seq, value=fn())
        except Stopped as exc:
            send(seq, error=str(exc))
        except Exception:
            send(
                seq,
                error="Could not complete the archive request. Check the selection and try again.",
            )

    def handle(req):
        a = archives[req.get("demo") is True]
        seq = req["seq"]
        if req.get("action") != "ask":
            return reply(seq, lambda: a.dispatch(req))
        # Register before accepting the next cancel. Generation runs off the input thread.
        try:
            if a.mode != "recorded" and not a.store._prefs()["enabled"]:
                raise Stopped(
                    "Inference is off. Enable Flint or search the archive directly."
                )
            job = a.ask.begin(req)
        except Stopped as exc:
            return send(seq, error=str(exc))
        except Exception:
            return send(
                seq,
                error="Could not open the archive snapshot. Check the selection and try again.",
            )
        generate = None if a.mode == "recorded" else a.generate
        threading.Thread(
            target=reply, args=(seq, lambda: a.ask.run(job, generate)), daemon=True
        ).start()

    stream = sys.stdin.buffer
    try:
        started = False
        while header := stream.read(4):
            size = struct.unpack("=I", header)[0]
            if not 0 < size <= 4 * 1024 * 1024:
                break
            req = json.loads(stream.read(size))
            if not started:
                archives[False].portraits.start(
                    done, lambda: send(0, portraitsChanged=True)
                )
                start_workers(list(archives.values()), engine, done)
                started = True
            handle(req)
    finally:
        done.set()
        engine.release(force=True)


if __name__ == "__main__":
    main()
