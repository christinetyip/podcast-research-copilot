"""One volatile candidate per private host. No writes until intentional capture."""

import sqlite3
import time
from dataclasses import dataclass

from copilot.editorial import EchoedSuggestion
from copilot.store import checked


def extract(*args):
    from copilot.editorial import extract as assess

    return assess(*args)


@dataclass
class Candidate:
    token: str
    post: dict
    expires: float
    running: bool = False
    result: dict | None = None
    job: dict | None = None
    echoed: bool = False

    def matches(self, token, post):
        return self.token == token and all(
            self.post[k] == post[k]
            for k in ("id", "handle", "author", "body", "published")
        )


class Preview:
    """All transitions except the expensive work run under the archive lock."""

    def __init__(self, archive):
        self.archive = archive
        self.store = archive.store
        self.current = None
        self.interrupted = None
        # Only the ID and revision of a committed save can carry a retry.
        self.echoed_revision = None

    def busy(self):
        return any(not j.published for j in self.archive.ask.jobs.values()) or bool(
            self.store.db.execute(
                "SELECT 1 FROM posts WHERE status IN ('pending','running') LIMIT 1"
            ).fetchone()
        )

    def cancel(self, token=None):
        if self.current and (token is None or token == self.current.token):
            self.current = None

    def expire(self):
        if self.current and time.monotonic() >= self.current.expires:
            self.cancel()

    def offer(self, token, post):
        self.expire()
        if (
            not token
            or self.store.demo
            or not self.store._prefs()["enabled"]
            or self.archive.engine.client is None
            or self.busy()
            or self.store._row(post["id"])
            or self.store.db.execute(
                "SELECT 1 FROM tombstones WHERE id=?", (post["id"],)
            ).fetchone()
        ):
            return False
        if not self.archive.engine.lock.acquire(blocking=False):
            return False
        self.archive.engine.lock.release()
        self.current = Candidate(token, post, time.monotonic() + 3)
        return True

    def recover(self):
        # A promoted preview may encounter a full disk on the Chrome input
        # thread. Requeue only its exact revision, never an edit or a resave.
        with self.store.lock:
            if self.interrupted:
                self.store.defer(self.interrupted)
                self.interrupted = None

    def claim(self):
        """Consume the hint only for its pending revision, before claim changes it."""
        with self.store.lock:
            if not self.echoed_revision:
                return self.store.claim(), False
            pid, rev = self.echoed_revision
            row = self.store._row(pid)
            if not row or row["rev"] != rev or row["status"] != "pending":
                self.echoed_revision = None
            job = self.store.claim()
            if self.echoed_revision and job and job["id"] == pid:
                self.echoed_revision = None
                return job, True
            return job, False

    def publish(self, job, result):
        try:
            if result is None:
                self.store.defer(job)
            else:
                self._publish(job, result)
        except sqlite3.OperationalError:
            self.interrupted = {"id": job["id"], "rev": job["rev"]}

    def _publish(self, job, result):
        # The source was saved independently. A cited pitch can disappear while
        # Flint is running, so reject a stale link without losing the receipt.
        try:
            self.store.finish(job, result)
        except (ValueError, KeyError, TypeError):
            self.store.fail(job, "Invalidated proposal")

    def capture(self, token, post, gesture_ms=None):
        self.expire()
        pid = post["id"]
        existing = self.store._row(pid)
        # Only a new foreground gesture may cross a removal. The outbox
        # never receives the gesture, and a later delete invalidates the revision.
        if (
            existing is None
            and type(gesture_ms) is int
            and post.get("inspected")
            and post.get("keep")
            and 0 < gesture_ms <= int(time.time() * 1000)
        ):
            removed = self.store.db.execute(
                "SELECT removed_rev,removed_ms FROM tombstones WHERE id=?", (pid,)
            ).fetchone()
            if removed and gesture_ms > removed["removed_ms"]:
                return self.store.handle(
                    dict(action="resave", post=post, removedRev=removed["removed_rev"])
                )
        # Always persist the intentional original first. A failed or dropped
        # preview must never prevent an ordinary extraction.
        self.store.handle(dict(action="capture", post=post))
        row = self.store._row(pid)
        c = self.current
        if c and c.post["id"] == pid:
            self.cancel()
            if (
                row
                and not existing
                and row["status"] == "pending"
                and (c.running or c.result or c.echoed)
                and c.matches(token, post)
                and row["body"] == post["body"]
                and post.get("inspected")
            ):
                if c.echoed:
                    self.echoed_revision = (pid, row["rev"])
                else:
                    c.job = self.store.claim(pid)
                    if c.job and c.result:
                        self.publish(c.job, c.result)
        if row is None and post.get("inspected") and post.get("keep"):
            return dict(
                saved=False, previous=False, removedRev=self.store.removal_revision(pid)
            )
        return dict(
            saved=bool(row and row["kept"]),
            previous=bool(existing and existing["kept"]),
        )

    def run(self, done):
        with self.store.lock:
            self.expire()
            c = self.current
            if not c or c.running or c.result or c.echoed:
                return False
            c.running = True

        def stale():
            with self.store.lock:
                self.expire()
                if done.is_set() or not self.store._prefs()["enabled"]:
                    return True
                if c.job:
                    row = self.store._row(c.job["id"])
                    return (
                        not row
                        or row["rev"] != c.job["rev"]
                        or row["status"] != "running"
                    )
                return self.current is not c or self.busy()

        class Guarded:
            def __init__(self, client):
                self.client = client

            def complete(self, *args, **kwargs):
                if stale():
                    raise RuntimeError("Retired hover")
                return self.client.complete(*args, **kwargs)

        result = None
        echoed = False
        try:
            body = c.post["body"]
            if not stale():
                hints = self.store.pitch_candidates(body, c.post["id"])
                result = self.archive.engine.warm_preview(
                    lambda client: extract(Guarded(client), body, hints), stale
                )
                if result:
                    checked(result, "live")
        except EchoedSuggestion:
            # Never spend a second call on a passing hover.
            echoed = True
        except Exception:
            # Never log model input, raw replies or provisional errors.
            result = None
        with self.store.lock:
            if c.job:
                if echoed:
                    self.echoed_revision = (c.job["id"], c.job["rev"])
                self.publish(c.job, result)
            elif self.current is c:
                if (result or echoed) and not stale():
                    c.result = result
                    c.echoed = echoed
                    c.running = False
                else:
                    self.cancel()
        return True
