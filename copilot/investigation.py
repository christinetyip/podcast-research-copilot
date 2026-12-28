"""One investigation, one absolute deadline. Generation has no archive access."""

import threading
import time
from dataclasses import dataclass, field
from queue import Empty, Queue

BUDGET = 60.0
TIMEOUT = "Time ran out. Narrow the question or try again when Flint is available."
DELETED = "A source was deleted. Review the remaining sources and press Ask Flint to ask again."
CANCELLED = "Investigation cancelled. Review the scope and ask again."
FAILED = "Flint could not finish. Check the inference connection and try again."
NO_MATCH = "No matching originals in this selection. Widen the scope or change the search terms."


class Stopped(Exception):
    """Safe to display in the extension."""


@dataclass
class Request:
    token: str
    question: str
    scope: dict
    deadline: float
    as_of: int
    view: object
    revision: int
    ids: tuple = ()
    members: frozenset = frozenset()
    running: bool = False
    reviewed: list = field(default_factory=list)
    matches: int = 0
    retired: threading.Event = field(default_factory=threading.Event)
    published: bool = False
    result: dict | None = None
    sources: tuple = ()

    def close_view(self):
        if self.view is not None:
            self.view.db.close()
            self.view = None


class Investigations:
    def __init__(self, store, vector=lambda _: None, clock=time.monotonic):
        self.store, self.vector, self.clock = store, vector, clock
        self.jobs = {}

    def cancel(self, token):
        with self.store.lock:
            job = self.jobs.pop(token, None)
            if job:
                job.retired.set()
                if not job.running:
                    job.close_view()
                job.reviewed.clear()
                job.ids = ()
                job.members = frozenset()
        return True

    def save(self, token, duration):
        with self.store.lock:
            job = self.jobs.get(token)
            if not job or not job.published or not job.result:
                raise Stopped(
                    "This session ended. Check Saved answers before asking again."
                )
            return self.store.save_answer(job, duration)

    def _deleted(self, job):
        if self.jobs.get(job.token) is not job or job.retired.is_set():
            raise Stopped(CANCELLED)
        # Compare only explicit removals, never live bookmark, category or extraction values.
        if not job.ids:
            return False
        return not job.members.isdisjoint(
            row[0]
            for row in self.store.db.execute(
                "SELECT id FROM tombstones WHERE removed_rev>?", (job.revision,)
            )
        )

    def _guard(self, job):
        if self._deleted(job):
            raise Stopped(DELETED)

    def valid(self, token):
        with self.store.lock:
            job = self.jobs.get(token)
            if not job or not job.published:
                return None
            if self._deleted(job):
                self.cancel(token)
                return False
            return True

    def begin(self, req):
        token = req["token"]
        question = req["question"].strip()[:1000]
        if not token or not question:
            raise Stopped("Enter a question and try again.")
        seconds = min(BUDGET, max(0, int(req.get("remainingMs", 60000)) / 1000))
        # Reserve a little time for final validation, native messaging and paint.
        deadline = self.clock() + seconds - min(0.5, seconds * 0.1)
        scope = {
            k: v
            for k, v in req.get("scope", {}).items()
            if k
            in (
                "category",
                "topic",
                "subject",
                "subjectType",
                "filter",
                "pitch",
                "tool",
                "hours",
                "lastSeen",
                "originalOnly",
                "author",
                "q",
            )
        }

        with self.store.lock:
            if token in self.jobs:
                raise Stopped(
                    "Already investigating. Start a new question to try again."
                )
            while len(self.jobs) >= 32:
                self.cancel(next(iter(self.jobs)))
            as_of, view = self.store.snapshot()
            job = Request(
                token, question, scope, deadline, as_of, view, view._prefs()["revision"]
            )
            self.jobs[token] = job
        return job

    def run(self, job, generate=None):
        with self.store.lock:
            self._guard(job)
            if job.running or job.published:
                raise Stopped(
                    "This investigation has already started. Submit a new question."
                )
            job.running = True
        try:
            return self._run(job, generate)
        finally:
            with self.store.lock:
                job.close_view()
                job.running = False
                job.reviewed.clear()
                if not job.published and self.jobs.get(job.token) is job:
                    self.cancel(job.token)

    def _run(self, job, generate):
        if self.clock() >= job.deadline:
            raise Stopped(TIMEOUT)
        query = dict(job.scope, excludeNotes=True)
        if not any(query.get(k) for k in ("subject", "pitch", "tool", "q")):
            query["q"] = job.question
        if query.get("q") and not query.get("originalOnly"):
            query["vector"] = self.vector(query["q"])
        with self.store.lock:
            self._guard(job)
        ids = job.view._search(query, job.as_of, ids_only=True)
        with self.store.lock:
            self._guard(job)
            if self.clock() >= job.deadline:
                raise Stopped(TIMEOUT)
            if not ids:
                raise Stopped(NO_MATCH)
            job.ids = tuple(ids)
            job.members = frozenset(ids)
            job.matches = len(ids)
        # End the read transaction before inference. The live archive can keep writing.
        for start in range(0, min(12, job.matches), 4):
            with self.store.lock:
                self._guard(job)
                if self.clock() >= job.deadline:
                    if not job.reviewed:
                        raise Stopped(TIMEOUT)
                    job.published = True
                    return self._result(job, None, TIMEOUT, generate is not None)
                for pid in job.ids[start : start + 4]:
                    job.reviewed.append(
                        job.view._post(job.view._row(pid), private=False)
                    )
        job.close_view()
        with self.store.lock:
            self._guard(job)
            evidence = []
            for p in job.reviewed:
                record = {
                    k: p[k] for k in ("id", "handle", "body", "finding", "caveat")
                }
                if p.get("entityMatches"):
                    record["matchBasis"] = (
                        "Local grouping only. Use original wording for versions. "
                        + ", ".join(
                            f"{m['name']} ({m['certainty']})"
                            for m in p["entityMatches"]
                        )
                    )
                evidence.append(record)
        response = Queue(maxsize=1)
        retired = threading.Event()

        def cancelled():
            if retired.is_set() or job.retired.is_set() or self.clock() >= job.deadline:
                return True
            with self.store.lock:
                return job.retired.is_set() or self._deleted(job)

        def worker():
            try:
                if not cancelled():
                    response.put((generate(job.question, evidence, cancelled), ""))
            except Exception:
                response.put((None, FAILED))

        if generate:
            threading.Thread(target=worker, daemon=True).start()
        else:
            response.put(
                (
                    (
                        "Compare the original reports below. This demo shows source retrieval only.",
                        "No live synthesis was performed.",
                    ),
                    "",
                )
            )
        try:
            while True:
                left = job.deadline - self.clock()
                try:
                    value, reason = response.get(timeout=max(0, min(left, 0.10)))
                except Empty:
                    value, reason = None, ""
                with self.store.lock:
                    self._guard(job)
                    if self.clock() >= job.deadline:
                        value, reason = None, TIMEOUT
                    if value is None and not reason:
                        continue
                    result = self._result(job, value, reason, generate is not None)
                    job.published = True
                    return result
        finally:
            retired.set()

    @staticmethod
    def _result(job, value, reason, live):
        take, unknown = value or (
            "Only the following source reports are available.",
            "The investigation did not finish.",
        )
        if len(job.reviewed) < job.matches and not reason:
            reason = "The evidence limit was reached. Narrow the selection for a fuller review."
        reports = [
            dict(post=p, text=p["finding"] or p["body"][:180]) for p in job.reviewed
        ]
        result = dict(
            token=job.token,
            reports=reports,
            matches=job.matches,
            examined=len(reports),
            restarts=0,
            asOf=job.as_of,
            reason=reason,
            take=take,
            unknown=unknown,
            partial=bool(reason or not live),
            origin="live" if live and value else "sources" if live else "demo",
            testers=len(
                {
                    p["handle"].casefold()
                    for p in job.reviewed
                    if p.get("kind") == "firsthand"
                }
            ),
            repeats=len(reports) - len({p["body"] for p in job.reviewed}),
            relayed=sum(p.get("kind") == "repeat" for p in job.reviewed),
        )
        job.result = {k: v for k, v in result.items() if k != "reports"}
        job.sources = tuple(p["id"] for p in job.reviewed)
        return result
