"""Private archive: durable source rows, disposable extraction, user-owned overlays.

Each public operation is serialized on one connection. Model generation and embedding
run outside the lock. A monotonically increasing token protects jobs across reset,
post expansion, retry and deletion. The content script never gets private notes.
"""

import hashlib
import json
import math
import re
import sqlite3
import threading
import time
from array import array
from collections import Counter
from functools import wraps
from pathlib import Path

from copilot import entities, languages, pitches, portraits
from copilot.taxonomy import mentioned, named_tools

DAY = 86400
WINDOW = 2 * DAY
RECENT = 7 * DAY
META = (
    "category",
    "kind",
    "topics",
    "product",
    "tools",
    "title",
    "finding",
    "caveat",
    "take",
)
OVERRIDES = ("category", "topics", "finding", "caveat", "take")
DEFAULT = {k: [] if k in ("topics", "tools") else "" for k in META}
NORMAL_ID = re.compile(
    r"(?:[0-9]{1,22}|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})", re.IGNORECASE
)
STOP_WORDS = frozenset(
    re.findall(
        r"\w+",
        """
    a about an and are as at be by can do does for from get got had has have he her him his how
    i in is it its me my of on or our she should that the their there these they this to was
    were what when which who why with would you your
""",
    )
)


def terms_in(text):
    """Fold common inflections only in the secondary keyword score. Keep exact hits intact."""
    for token in re.findall(r"\w+", text):
        if token in STOP_WORDS:
            continue
        if token.isascii() and token.isalpha():
            if (
                len(token) >= 4
                and token.endswith("s")
                and not token.endswith(("ss", "is", "us"))
            ):
                token = token[:-1]
            if len(token) >= 6 and token.endswith("ing"):
                token = token[:-3]
                if token[-1] == token[-2]:
                    token = token[:-1]
            elif len(token) >= 4 and token.endswith("e") and token[-2] not in "aeiou":
                # Match spelling changes such as code/coding and save/saving.
                token = token[:-1]
        yield token


def short(value, length=100):
    return " ".join(str(value or "").split())[:length]


def key(value):
    return short(value).casefold()


def names(values):
    if not isinstance(values, list):
        raise TypeError("Expected a list of labels")
    result = {}
    for value in values:
        if isinstance(value, str) and key(value):
            result.setdefault(key(value), short(value))
    return list(result.values())


checked = pitches.check


def unit(vector):
    if vector is None:
        return None
    v = array("f", vector)
    mag = math.sqrt(sum(x * x for x in v))
    if not mag or not math.isfinite(mag) or len(v) > 8192:
        return None
    return array("f", (x / mag for x in v))


def similarity(vec, blob):
    if vec is None or not blob or len(blob) != vec.itemsize * len(vec):
        return 0
    return sum(map(float.__mul__, vec, memoryview(blob).cast("f")))


def scored_rows(cursor, vector):
    """Bound allocation to one batch. Never reuse a matrix after edits or deletion."""
    if vector is None:
        for row in cursor:
            yield row, 0
        return
    try:
        import numpy as np
    except ImportError:
        for row in cursor:
            yield row, similarity(vector, row["vector"])
        return
    query = np.asarray(vector, dtype=np.float32)
    width = query.nbytes
    zero = bytes(width)
    while batch := cursor.fetchmany(512):
        data = b"".join(
            row["vector"] if row["vector"] and len(row["vector"]) == width else zero
            for row in batch
        )
        matrix = np.frombuffer(data, dtype=np.float32).reshape(len(batch), -1)
        for row, score in zip(batch, np.einsum("ij,j->i", matrix, query)):
            yield row, float(score)


def literal(name, body):
    return bool(
        name
        and re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", body, re.IGNORECASE)
    )


def transaction(fn):
    @wraps(fn)
    def locked(self, *args, **kwargs):
        with self.lock:
            now = int(time.time())
            if now >= self.next_prune:
                # Retention is independent of whether the next request succeeds.
                with self.db:
                    self._prune(now)
            with self.db:
                return fn(self, *args, **kwargs)

    return locked


class Store:
    def __init__(self, path, *, demo=False):
        self.lock = threading.RLock()
        self.demo = bool(demo)
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.create_function("literal", 2, literal)
        self.db.executescript("""
            PRAGMA foreign_keys=ON;
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS prefs(
                id INTEGER PRIMARY KEY CHECK(id=1),enabled INTEGER,retention INTEGER,
                revision INTEGER, demo INTEGER);
            CREATE TABLE IF NOT EXISTS posts(
                id TEXT PRIMARY KEY, rev INTEGER NOT NULL, handle TEXT, author TEXT,
                body TEXT, published INTEGER, seen INTEGER, read INTEGER, inspected INTEGER,
                bookmarked INTEGER, local_save INTEGER DEFAULT 0, note TEXT DEFAULT '',
                status TEXT, machine TEXT DEFAULT '{}', manual TEXT DEFAULT '{}',
                product TEXT DEFAULT '', subject TEXT DEFAULT '', words TEXT DEFAULT '',
                vector BLOB);
            CREATE INDEX IF NOT EXISTS by_subject ON posts(subject COLLATE NOCASE,published DESC);
            CREATE INDEX IF NOT EXISTS by_product ON posts(product COLLATE NOCASE,published DESC);
            CREATE INDEX IF NOT EXISTS needs_vector ON posts(inspected DESC,bookmarked DESC,seen DESC) WHERE vector IS NULL;
            CREATE INDEX IF NOT EXISTS by_publication ON posts(published DESC);
            CREATE INDEX IF NOT EXISTS by_seen ON posts(seen);
            CREATE INDEX IF NOT EXISTS by_status ON posts(status,inspected DESC,bookmarked DESC,rev);
            CREATE TABLE IF NOT EXISTS links(
                id TEXT REFERENCES posts(id) ON DELETE CASCADE,
                kind TEXT, slug TEXT, name TEXT, PRIMARY KEY(id,kind,slug));
            CREATE INDEX IF NOT EXISTS label_lookup ON links(kind,slug,id);
            CREATE TABLE IF NOT EXISTS custom(kind TEXT,slug TEXT,name TEXT,PRIMARY KEY(kind,slug));
            CREATE TABLE IF NOT EXISTS tombstones(id TEXT PRIMARY KEY, removed_rev INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS answers(
                token TEXT PRIMARY KEY, question TEXT NOT NULL, selection TEXT NOT NULL,
                payload TEXT NOT NULL, duration TEXT, saved INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS answer_sources(
                token TEXT REFERENCES answers(token) ON DELETE CASCADE,
                idx INTEGER, pid TEXT REFERENCES posts(id) ON DELETE SET NULL,
                PRIMARY KEY(token,idx));
            CREATE INDEX IF NOT EXISTS source_use ON answer_sources(pid);
        """)
        if "removed_rev" not in {
            r[1] for r in self.db.execute("PRAGMA table_info(tombstones)")
        }:
            self.db.execute(
                "ALTER TABLE tombstones ADD COLUMN removed_rev INTEGER NOT NULL DEFAULT 0"
            )
        if "removed_ms" not in {
            r[1] for r in self.db.execute("PRAGMA table_info(tombstones)")
        }:
            self.db.execute(
                "ALTER TABLE tombstones ADD COLUMN removed_ms INTEGER NOT NULL DEFAULT 0"
            )
        portraits.install(self.db)
        pitches.install(self.db)
        if "tokens" not in {r[1] for r in self.db.execute("PRAGMA table_info(posts)")}:
            self.db.execute("ALTER TABLE posts ADD COLUMN tokens TEXT")
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO prefs VALUES (1,0,90,0,?)", (int(self.demo),)
            )
        if bool(self._prefs()["demo"]) != self.demo:
            self.db.close()
            raise ValueError("Archive mode mismatch")
        languages.install(self.db)
        migrate_tools = entities.install(self.db)
        with self.db:
            if "kept" not in {
                r[1] for r in self.db.execute("PRAGMA table_info(posts)")
            }:
                self.db.execute("BEGIN")
                self.db.execute(
                    "ALTER TABLE posts ADD COLUMN kept INTEGER NOT NULL DEFAULT 0"
                )
                # The original personal archive was curated before upgrading.
                # Protect only rows still present, before the first expiry pass.
                if not self.demo:
                    self.db.execute("UPDATE posts SET kept=1")
                # Rebuild derived labels once. Keep originals, raw model output and manual overrides.
                for (pid,) in self.db.execute(
                    "SELECT id FROM posts WHERE status='ready'"
                ).fetchall():
                    self._project(pid)
                self._tick()
            if migrate_tools:
                # Collect raw language evidence before resolving earlier uses.
                for row in self.db.execute(
                    "SELECT id,body,machine,manual FROM posts WHERE status='ready'"
                ):
                    languages.index(self.db, row)
            if (
                migrate_tools
                or self.db.execute(
                    "SELECT 1 FROM links WHERE kind='tool' AND NOT EXISTS (SELECT 1 FROM tool_identity t WHERE t.id=links.id) LIMIT 1"
                ).fetchone()
            ):
                for (pid,) in self.db.execute(
                    "SELECT id FROM posts WHERE status='ready'"
                ).fetchall():
                    self._project(pid, refresh=False)
                entities.reassess(
                    self.db,
                    [
                        r[0]
                        for r in self.db.execute(
                            "SELECT DISTINCT family FROM tool_identity"
                        )
                    ],
                )
                self.db.execute(f"PRAGMA user_version={entities.POLICY}")
                self._tick()
            self._prune(int(time.time()))
            self._retry(("running",))

    def close(self):
        with self.lock:
            self.db.close()

    def _prefs(self):
        return self.db.execute("SELECT * FROM prefs").fetchone()

    def _tick(self):
        self.db.execute("UPDATE prefs SET revision=revision+1")
        return self._prefs()["revision"]

    def _prune(self, now):
        cutoff = now - self._prefs()["retention"] * DAY
        expired = [
            r[0]
            for r in self.db.execute(
                "SELECT id FROM posts WHERE seen<? AND kept=0 AND bookmarked=0 AND note=''",
                (cutoff,),
            )
        ]
        changed = entities.families(self.db, expired)
        lost = languages.anchors(self.db, expired)
        if self.db.execute(
            "DELETE FROM posts WHERE seen<? AND kept=0 AND bookmarked=0 AND note=''",
            (cutoff,),
        ).rowcount:
            pitches.drop_orphan_claims(self)
            self._refresh_languages(lost)
            entities.reassess(self.db, changed)
            self._tick()
        self.next_prune = now + 300

    @transaction
    def reset(self):
        if not self.demo:
            raise PermissionError("Only a demo archive can be reset")
        for table in ("answers", "posts", "pitch", "tombstones", "custom"):
            self.db.execute("DELETE FROM " + table)
        self.db.execute("UPDATE prefs SET enabled=0,retention=90")
        self._tick()
        return True

    def _row(self, pid):
        return self.db.execute("SELECT * FROM posts WHERE id=?", (pid,)).fetchone()

    def _post(self, row, private=True):
        if not row:
            return None
        p = {
            k: row[k]
            for k in ("id", "handle", "author", "body", "published", "seen", "status")
        }
        for k in ("read", "inspected", "bookmarked", "kept"):
            p[k] = bool(row[k])
        p["note"] = row["note"] if private else ""
        p["origin"] = "source"
        p.update(DEFAULT, topics=[])
        machine = json.loads(row["machine"])
        p.update({k: machine[k] for k in (*META, "origin") if k in machine})
        if machine.get("origin") == "live":
            p["kind"] = pitches.evidence_kind(p["kind"], p["body"])
        p["tools"] = mentioned([p["product"], *p["tools"]], p["body"])
        if machine.get("origin") == "live":
            p["tools"] = list(named_tools(p["tools"]))
            if p["product"] not in p["tools"]:
                p["product"] = next(iter(p["tools"]), "")
        spellings = languages.apply(self.db, p) if machine else {}
        if spellings:
            p["tools"] = names(p["tools"])[:6]
        manual = json.loads(row["manual"])
        binding = pitches.binding(self.db, p["id"])
        p["pitchId"] = binding[0] if binding else ""
        p["editorial"] = (
            dict(
                machine,
                kind=p["kind"],
                action=binding[1] if binding else machine.get("action", ""),
            )
            if machine.get("action")
            else {}
        )
        if "finding" in manual and p["editorial"]:
            p["editorial"]["addition"] = manual["finding"]
        if "take" in manual and p["editorial"]:
            p["editorial"]["addition"] = manual["take"]
        if "caveat" in manual and p["editorial"]:
            p["editorial"]["challenge"] = manual["caveat"]
        # A local identity correction belongs to one source. Never teach the
        # model that every future use of an ambiguous nickname is this version.
        aliases = manual.get("toolAliases", {})
        if private:
            p["sourceTools"] = list(p["tools"])
            p["toolAliases"] = aliases
        if aliases and machine:
            literal_names = mentioned(list(aliases), p["body"])
            if private:
                p["sourceTools"] = names([*p["tools"], *literal_names])
            mapping = {key(v): aliases[key(v)] for v in literal_names}
            p["tools"] = names(
                [mapping.get(key(v), v) for v in [*p["tools"], *literal_names]]
            )
            p["product"] = mapping.get(key(p["product"]), p["product"])

        # Normalize the projection only. The original, extraction, and any
        # user-pinned spelling remain independent of the display name.
        def display(name):
            return (
                name
                if name in aliases.values()
                else spellings.get(key(name), entities.spelling(name))
            )

        p["tools"] = names([display(v) for v in p["tools"]])
        p["product"] = display(p["product"])
        p.update({k: v for k, v in manual.items() if k in OVERRIDES})
        p["manual"] = list(manual)
        p["entityMatches"] = entities.details(self.db, p["id"])
        p["localSave"] = bool(row["local_save"] and row["bookmarked"])
        if p["status"] == "pending" and not self._prefs()["enabled"]:
            p["status"] = "offline"
        return p

    def _refresh_languages(self, slugs, exclude=None):
        for other in languages.dependents(self.db, slugs) - {exclude}:
            self._project(other, update_spans=False)

    def _project(self, pid, refresh=True, update_spans=True):
        """Rebuild searchable fields and label memberships from the effective overlay."""
        row = self._row(pid)
        changed = languages.index(self.db, row) if refresh and update_spans else set()
        p = self._post(row)
        entities.project(self.db, p, refresh=refresh)
        self.db.execute("DELETE FROM links WHERE id=?", (pid,))
        for kind, labels in (
            ("category", [p["category"]]),
            ("tool", p["tools"]),
        ):
            self.db.executemany(
                "INSERT OR IGNORE INTO links VALUES(?,?,?,?)",
                ((pid, kind, key(v), v) for v in labels if key(v)),
            )
        subject = p["product"] or next(iter(p["topics"]), "") or p["title"]
        words = [
            p[k]
            for k in (
                "handle",
                "author",
                "body",
                "title",
                "category",
                "product",
                "finding",
                "caveat",
                "take",
            )
        ]
        words.extend(p["topics"])
        words.extend(p["tools"])
        words = " ".join(words).casefold()
        tokens = " ".join(sorted(set(terms_in(words))))
        self.db.execute(
            "UPDATE posts SET subject=?,product=?,words=?,tokens=? WHERE id=?",
            (subject, p["product"], words, tokens, pid),
        )
        if changed:
            self._refresh_languages(changed, pid)

    @transaction
    def ingest(self, post, result=None):
        return self._capture(post, result, True)

    def removal_revision(self, pid):
        row = self.db.execute(
            "SELECT removed_rev FROM tombstones WHERE id=?", (pid,)
        ).fetchone()
        return row[0] if row else None

    def _mark_removed(self, ids):
        # Keep the last deletion revision even after a new capture. A pre-delete
        # investigation must never attach its answer to the new copy.
        rev = self._tick()
        removed_ms = int(time.time() * 1000)
        self.db.executemany(
            "INSERT OR REPLACE INTO tombstones(id,removed_rev,removed_ms) VALUES(?,?,?)",
            [(pid, rev, removed_ms) for pid in ids],
        )

    def _resave(self, req):
        post = req["post"]
        pid = post["id"]
        revision = req.get("removedRev")
        if (
            self.demo
            or type(revision) is not int
            or post.get("inspected") is not True
            or post.get("keep") is not True
        ):
            raise ValueError("Invalid save request")
        # Hold the SQLite write lock across the check and insert.
        self.db.execute("BEGIN IMMEDIATE")
        if self.removal_revision(pid) != revision:
            raise ValueError("The post changed. Open it again on X.")
        previous = self._row(pid)
        if previous is None:
            self._capture(post, resave=True)
        row = self._row(pid)
        return dict(saved=bool(row and row["kept"]), previous=bool(previous))

    def _capture(self, post, result=None, fixture=False, *, resave=False):
        pid = str(post["id"])
        handle = str(post["handle"]).lstrip("@")
        body = str(post.get("body") or "").strip()[:30000]
        if (
            not NORMAL_ID.fullmatch(pid)
            or not re.fullmatch(r"[a-zA-Z0-9_]{1,30}", handle)
            or not body
        ):
            raise ValueError("Invalid source")
        if not resave and self.removal_revision(pid) is not None:
            current = self._row(pid)
            if (
                not current
                or int(post.get("seen", 0)) <= current["seen"]
                or current["handle"] != handle
                or current["published"] != int(post["published"])
            ):
                return True
        now = int(time.time())
        seen = min(now, int(post.get("seen", now)))
        published = int(post["published"])
        old = self._row(pid)
        parent = str(post.get("replyTo", ""))
        saved = bool(post.get("xbookmark") or (fixture and post.get("bookmarked")))
        read = bool(post.get("read"))
        inspected = bool(post.get("inspected"))
        keep = inspected and post.get("keep") is True
        rev = self._tick()

        def remember_photo():
            if (
                not self.demo
                and keep
                and (not old or old["handle"].casefold() == handle.casefold())
            ):
                portraits.observe(self.db, post, rev)

        if old is None:
            self.db.execute(
                """INSERT INTO posts(id,rev,handle,author,body,published,seen,read,
                inspected,kept,bookmarked,note,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,'pending')""",
                (
                    pid,
                    rev,
                    handle,
                    short(post.get("author") or handle),
                    body,
                    published,
                    seen,
                    read,
                    inspected,
                    keep,
                    saved,
                    short(post.get("note"), 4000) if fixture else "",
                ),
            )
            if parent != pid and NORMAL_ID.fullmatch(parent):
                self.db.execute("INSERT INTO reply_parent VALUES(?,?)", (pid, parent))
        else:
            if (
                parent != pid
                and NORMAL_ID.fullmatch(parent)
                and old["handle"] == handle
                and old["body"] == body
            ):
                if self.db.execute(
                    "INSERT OR IGNORE INTO reply_parent VALUES(?,?)", (pid, parent)
                ).rowcount:
                    entities.reassess(self.db, entities.families(self.db, [pid]))
            self.db.execute(
                """UPDATE posts SET read=max(read,?),inspected=max(inspected,?),kept=max(kept,?),
                seen=max(seen,?),bookmarked=CASE WHEN local_save THEN bookmarked
                ELSE max(bookmarked,?) END WHERE id=?""",
                (read, inspected, keep, seen, saved, pid),
            )
            if body != old["body"]:
                if len(body) > len(old["body"]) and body.startswith(
                    old["body"].rstrip("…")
                ):
                    self.db.execute("DELETE FROM contribution WHERE id=?", (pid,))
                    pitches.drop_orphan_claims(self)
                    self.db.execute(
                        """UPDATE posts SET body=?,rev=?,vector=NULL,machine='{}',
                                    status='pending' WHERE id=?""",
                        (body, rev, pid),
                    )
                else:
                    return True
            elif not result:
                remember_photo()
                return True
        if result is not None:
            origin = result.get("origin", "live")
            if origin not in ("authored", "recorded", "live"):
                raise ValueError("Unknown origin")
            machine = checked(result, origin)
            pitches.attach(self.db, pid, machine, body)
            self.db.execute(
                "UPDATE posts SET machine=?,status='ready',rev=? WHERE id=?",
                (json.dumps(machine), rev, pid),
            )
        remember_photo()
        self._project(pid)
        if seen < now - DAY * self._prefs()["retention"]:
            self._prune(now)
        return True

    @transaction
    def claim(self, pid=None):
        if not self._prefs()["enabled"]:
            return None
        row = self.db.execute(
            """SELECT id,rev,body FROM posts WHERE status='pending'
            AND (? IS NULL OR id=?) ORDER BY inspected DESC,bookmarked DESC,rev LIMIT 1""",
            (pid, pid),
        ).fetchone()
        if not row:
            return None
        rev = self._tick()
        self.db.execute(
            "UPDATE posts SET status='running',rev=? WHERE id=?", (rev, row["id"])
        )
        return dict(row, rev=rev)

    @transaction
    def finish(self, job, result):
        machine = checked(result, "live")
        pitches.correct_returning_author(self.db, job["id"], machine, job["body"])
        updated = self.db.execute(
            """UPDATE posts SET machine=?,status='ready' WHERE
            id=? AND rev=? AND status='running'""",
            (json.dumps(machine), job["id"], job["rev"]),
        ).rowcount
        if updated:
            pitches.attach(self.db, job["id"], machine, job["body"])
            pitches.drop_orphan_claims(self)
            self._project(job["id"])
            self._tick()
        return bool(updated)

    @transaction
    def defer(self, job):
        """Return only the interrupted claim to the durable queue."""
        changed = self.db.execute(
            """UPDATE posts SET status='pending' WHERE
            id=? AND rev=? AND status='running'""",
            (job["id"], job["rev"]),
        ).rowcount
        if changed:
            self._tick()
        return bool(changed)

    @transaction
    def fail(self, job, error):
        changed = self.db.execute(
            """UPDATE posts SET status='failed' WHERE
            id=? AND rev=? AND status='running'""",
            (job["id"], job["rev"]),
        ).rowcount
        if changed:
            self._tick()
        return bool(changed)

    def _retry(self, statuses):
        for status in statuses:
            if self.db.execute(
                "UPDATE posts SET status='pending' WHERE status=?", (status,)
            ).rowcount:
                self._tick()

    @transaction
    def retry(self):
        self._retry(("failed",))
        return True

    @transaction
    def unindexed(self):
        row = self.db.execute("""SELECT id,body,rev FROM posts WHERE vector IS NULL
            ORDER BY inspected DESC,bookmarked DESC,seen DESC LIMIT 1""").fetchone()
        return dict(row) if row else None

    @transaction
    def add_vector(self, job, vector):
        vec = unit(vector)
        if vec is None:
            return False
        updated = self.db.execute(
            "UPDATE posts SET vector=? WHERE id=? AND rev=?",
            (vec.tobytes(), job["id"], job["rev"]),
        ).rowcount
        if updated:
            self._tick()
        return bool(updated)

    def pitch_candidates(self, body, pid=""):
        with self.lock:
            return pitches.candidates(self.db, body, pid)

    def _overview(self, now):
        prefs = self._prefs()
        fields = self.db.execute(
            """SELECT count(*) total,total(bookmarked) bookmarked,
            total(seen>=?) recent,total(status IN ('pending','running')) pending,
            total(status='failed') failed,total(status='ready') analyzed FROM posts""",
            (now - RECENT,),
        ).fetchone()
        result = {k: int(v) for k, v in dict(fields).items()}
        result.update(
            revision=prefs["revision"],
            enabled=bool(prefs["enabled"]),
            retention=prefs["retention"],
            taxonomy={},
            engine="Local archive",
        )
        result["pitches"] = pitches.overview(self)
        return result

    @staticmethod
    def _tool_revision(row, post):
        # A note or another post changing shouldn't interrupt an edit. A
        # replacement, reanalysis or concurrent tool edit must invalidate it.
        state = [
            post["id"],
            row["rev"],
            post["tools"],
            json.loads(row["manual"]).get("toolAliases", {}),
        ]
        return hashlib.sha256(json.dumps(state).encode()).hexdigest()

    def _panel_tool(self, post, now, tool):
        """Resolve the clicked chip first, otherwise use the busiest Who else scope."""
        resolved = {key(m["direct"]): m["name"] for m in post["entityMatches"]}
        chips = {key(v): resolved.get(key(v), v) for v in post["tools"]}
        if tool:
            selected = chips.get(key(tool)) or chips.get(
                key(entities.spelling(short(tool)))
            )
            if selected:
                return selected
        # Preserve chip order on exact ties. Multiple spellings can resolve to
        # the same version, and tool_matches counts each post once per version.
        candidates = names(list(chips.values()))
        if len(candidates) < 2:
            return candidates[0] if candidates else post["product"]
        slugs = [key(v) for v in candidates]
        counts = {
            slug: (authors, posts)
            for slug, authors, posts in self.db.execute(
                f"""SELECT l.slug, count(DISTINCT lower(p.handle)), count(*)
                    FROM tool_matches l JOIN posts p USING(id)
                    WHERE l.slug IN ({",".join("?" for _ in slugs)})
                      AND p.published BETWEEN ? AND ? AND p.id<>?
                      AND lower(p.handle)<>?
                    GROUP BY l.slug""",
                (*slugs, now - WINDOW, now, post["id"], key(post["handle"])),
            )
        }
        return max(candidates, key=lambda v: counts.get(key(v), (0, 0)))

    def _panel(self, pid, now, tool=None):
        if self.db.execute(
            "UPDATE posts SET inspected=1 WHERE id=? AND inspected=0", (pid,)
        ).rowcount:
            self._tick()
        row = self._row(pid)
        post = self._post(row, private=False)
        out = {
            "post": post,
            "others": [],
            "authors": 0,
            "count": 0,
            "signal": "",
            "subject": "",
            "take": "",
            "comparison": None,
            "contextSource": None,
            "subjectType": "",
            "revision": self._prefs()["revision"],
        }
        if not post:
            return out
        if post["status"] == "ready":
            out["toolRevision"] = self._tool_revision(row, post)
        out["pitch"] = (
            pitches.pitch(self, post["pitchId"], panel=True)
            if post["pitchId"]
            else None
        )
        if out["pitch"] and post["editorial"].get("action") != "challenges":
            revision = self.db.execute(
                """SELECT p.id,p.handle,p.body,p.published,p.author FROM posts p
              JOIN contribution c USING(id) WHERE c.pitch=? AND p.id<>? AND c.decision='challenges'
              AND p.handle=? COLLATE NOCASE AND p.published>=? AND json_extract(p.machine,'$.kind')='correction'
              ORDER BY p.published DESC LIMIT 1""",
                (post["pitchId"], pid, post["handle"], post["published"]),
            ).fetchone()
            if revision:
                out["pitch"]["correction"] = dict(revision)
        subject = row["subject"]
        out.update(subject=subject, take=post["take"])
        if not subject and not post["tools"]:
            return out
        subject_type = "product" if post["product"] else "topic"
        out["subjectType"] = subject_type
        # Count secondary mentions too, without treating another product's
        # findings as evidence about the selected tool.
        mention = self._panel_tool(post, now, tool)
        out["mentionTool"] = mention
        out["matchCounts"] = {"explicit": 0, "confirmed": 0, "likely": 0}
        if mention:
            out["relatedTools"] = entities.related_tools(
                self.db, mention, now, exclude_author=post["handle"]
            )
            scope = "JOIN tool_matches l USING(id) WHERE l.slug=?"
            level = "l.level"
            params = (key(mention),)
        else:
            scope = "WHERE subject=? COLLATE NOCASE AND product=''"
            level = "0"
            params = (subject,)
        # Rank the entire window before limiting display. A repeat cannot bury a test.
        rows = self.db.execute(
            f"""
            SELECT id,handle,published,body,json_extract(machine,'$.origin') origin, {level} certainty, json_extract(machine,'$.kind') kind,
                COALESCE(json_extract(manual,'$.caveat'),json_extract(machine,'$.caveat'),'') limitation
            FROM posts {scope}
              AND published BETWEEN ? AND ? AND id<>? ORDER BY published DESC,id DESC""",
            (*params, now - WINDOW, now, pid),
        )
        people = {}
        for r in rows:
            h = key(r["handle"])
            if h == key(post["handle"]):
                continue
            out["count"] += 1
            out["matchCounts"][("explicit", "confirmed", "likely")[r["certainty"]]] += 1
            kind = (
                pitches.evidence_kind(r["kind"], r["body"])
                if r["origin"] == "live"
                else r["kind"]
            )
            tier = {
                "correction": 0,
                "firsthand": 1,
                "repeat": 5,
                "prediction": 4,
                "announcement": 4,
            }.get(kind, 2 if r["limitation"] else 3)
            # Within a source history let newer test evidence replace older tests,
            # without substituting a later repost for that author's experiment.
            if r["certainty"] == 2:
                tier += 10
            rank = (tier, -r["published"])
            if h not in people or (
                tier < people[h][0][0] and not (not r["kind"] and not people[h][2])
            ):
                people[h] = (rank, r["id"], r["kind"])
        out["authors"] = len(people)
        others = [
            self._post(self._row(i), private=False)
            for _, i, _ in sorted(people.values(), key=lambda x: x[0])[:8]
        ]
        out["others"] = others
        if people:
            out["signal"] = (
                f"{len(people)} other {'author' if len(people) == 1 else 'authors'} · 48h"
            )
        return out

    def snapshot(self):
        """Pin an independent read transaction before accepting later archive edits."""
        with self.lock:
            now = int(time.time())
            if now >= self.next_prune:
                with self.db:
                    self._prune(now)
            path = self.db.execute("PRAGMA database_list").fetchone()[2]
            view = object.__new__(Store)
            view.db = sqlite3.connect(path or ":memory:", check_same_thread=False)
            try:
                if not path:  # SQLite in-memory test archives have no WAL to read.
                    self.db.backup(view.db)
                view.db.row_factory = sqlite3.Row
                view.db.create_function("literal", 2, literal)
                view.db.execute("PRAGMA query_only=ON")
                view.db.execute("BEGIN")
                view._prefs()  # BEGIN alone does not establish a SQLite snapshot.
                return now, view
            except BaseException:
                view.db.close()
                raise

    def _search(self, req, now, *, ids_only=False):
        limit = min(100, max(1, int(req.get("limit", 50))))
        offset = max(0, int(req.get("offset", 0)))
        private = not req.get("excludeNotes")
        conditions, params = [], []
        if req.get("pitch"):
            conditions.append("id IN (SELECT id FROM contribution WHERE pitch=?)")
            params.append(req["pitch"])
        # Product detail uses the same primary and secondary mentions as the panel.
        # Existing links from before a spelling migration must still open.
        field = "tool" if req.get("tool") else "subject"
        if key(req.get(field)) and (
            field == "tool" or req.get("subjectType") != "topic"
        ):
            normalized = entities.spelling(short(req[field]))
            if (
                key(normalized) != key(req[field])
                and not self.db.execute(
                    "SELECT 1 FROM tool_identity WHERE slug=? LIMIT 1",
                    (key(req[field]),),
                ).fetchone()
            ):
                req = dict(req, **{field: normalized})
        if (
            key(req.get("subject"))
            and not req.get("tool")
            and req.get("subjectType") != "topic"
        ):
            if self.db.execute(
                "SELECT 1 FROM tool_identity WHERE slug=? LIMIT 1",
                (key(req["subject"]),),
            ).fetchone():
                req = dict(req, tool=req["subject"], subject="")
        for kind in ("category", "tool"):
            if kind == "tool" and key(req.get(kind)):
                conditions.append("id IN (SELECT id FROM tool_matches WHERE slug=?)")
                params.append(key(req[kind]))
            elif key(req.get(kind)):
                conditions.append(
                    "id IN (SELECT id FROM links WHERE kind=? AND slug=?)"
                )
                params.extend((kind, key(req[kind])))
        if key(req.get("subject")):
            name = short(req["subject"])
            subject_type = req.get("subjectType")
            if subject_type not in ("product", "topic"):
                subject_type = (
                    "product"
                    if self.db.execute(
                        "SELECT 1 FROM posts WHERE product=? COLLATE NOCASE LIMIT 1",
                        (name,),
                    ).fetchone()
                    else "topic"
                )
            conditions.append("subject=? COLLATE NOCASE AND (product<>'')=?")
            params.extend((name, int(subject_type == "product")))
        if req.get("hours"):
            date_column = "seen" if req.get("lastSeen") else "published"
            conditions.append(date_column + " BETWEEN ? AND ?")
            params.extend((now - 3600 * float(req["hours"]), now))
        if req.get("author"):
            conditions.append("handle=? COLLATE NOCASE")
            params.append(short(req["author"]).lstrip("@"))
        if req.get("filter"):
            f = req["filter"]
            filters = {
                "bookmarked": "bookmarked=1",
                "inspected": "inspected=1",
                "read": "read=1",
                "annotated": "note<>''",
                "recent": "seen>=?",
            }
            if f not in filters:
                raise ValueError("Unknown archive filter")
            conditions.append(filters[f])
            if f == "recent":
                params.append(now - RECENT)
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        order = (
            " ORDER BY seen DESC,id DESC"
            if req.get("lastSeen")
            else " ORDER BY published DESC,id DESC"
        )
        q = short(req.get("q"), 1000).casefold()
        vector = unit(req.get("vector"))
        if not q and vector is None:
            if ids_only:
                return [
                    r[0]
                    for r in self.db.execute(
                        "SELECT id FROM posts" + where + order, params
                    )
                ]
            total = self.db.execute(
                "SELECT COUNT(*) FROM posts" + where, params
            ).fetchone()[0]
            rows = self.db.execute(
                "SELECT * FROM posts" + where + order + " LIMIT ? OFFSET ?",
                [*params, limit, offset],
            )
            posts = [self._post(r, private) for r in rows]
        else:
            terms = set(terms_in(q))
            floor = float(req.get("minScore", 0.65))
            hits, frequencies = [], Counter()
            grouped = (
                {
                    r[0]
                    for r in self.db.execute(
                        "SELECT id FROM tool_identity WHERE slug=?",
                        (key(entities.spelling(q)),),
                    )
                }
                if q and not req.get("originalOnly")
                else set()
            )
            rows = self.db.execute(
                "SELECT id,body,words,tokens,note,vector FROM posts" + where + order,
                params,
            )
            for r, sim in scored_rows(rows, vector):
                if req.get("originalOnly") and q not in r["body"].casefold():
                    continue
                words = r["words"] + (" " + r["note"].casefold() if private else "")
                exact = bool(q and q in words) or r["id"] in grouped
                indexed = (
                    r["tokens"].split()
                    if r["tokens"] is not None
                    else terms_in(r["words"])
                )
                overlap = terms.intersection(indexed) if terms else set()
                if private and r["note"]:
                    overlap.update(terms.intersection(terms_in(r["note"].casefold())))
                if not exact and not overlap and (vector is None or sim < floor):
                    continue
                frequencies.update(overlap)
                base = 2 * exact + bool(q and q in r["body"].casefold()) + max(0, sim)
                hits.append((base, overlap, r["id"]))
            # Weight rare clues within the selected archive above common words,
            # while giving literal matches precedence over weak semantic results.
            weights = {t: 1 + math.log(len(hits) / n) for t, n in frequencies.items()}
            denominator = sum(weights.values()) or 1
            ranked = [
                (base + sum(weights[t] for t in overlap) / denominator, pid)
                for base, overlap, pid in hits
            ]
            ranked.sort(key=lambda pair: -pair[0])
            if ids_only:
                return [pid for _, pid in ranked]
            total = len(ranked)
            posts = [
                self._post(self._row(i), private)
                for _, i in ranked[offset : offset + limit]
            ]
        result = {"total": total, "posts": posts, "revision": self._prefs()["revision"]}
        if key(req.get("tool")):
            if not any(
                req.get(k)
                for k in (
                    "author",
                    "q",
                    "category",
                    "topic",
                    "pitch",
                    "filter",
                    "lastSeen",
                )
            ):
                result["relatedTools"] = entities.related_tools(
                    self.db, req["tool"], now, req.get("hours")
                )
            levels = Counter()
            if q or vector is not None:
                matched = {pid for _, pid in ranked}
                levels.update(
                    r[1]
                    for r in self.db.execute(
                        "SELECT id,level FROM tool_matches WHERE slug=?",
                        (key(req["tool"]),),
                    )
                    if r[0] in matched
                )
            else:
                levels.update(
                    r[0]
                    for r in self.db.execute(
                        "SELECT level FROM tool_matches WHERE slug=? AND id IN (SELECT id FROM posts"
                        + where
                        + ")",
                        [key(req["tool"]), *params],
                    )
                )
            result["matchCounts"] = dict(
                explicit=levels[0], confirmed=levels[1], likely=levels[2]
            )
        return result

    def _edit(self, pid, changes):
        row = self._row(pid)
        if not row:
            raise ValueError("This post is no longer in the archive")
        if not isinstance(changes, dict) or set(changes).difference(
            (*OVERRIDES, "bookmarked", "note", "toolAliases")
        ):
            raise ValueError("Only local metadata can be changed")
        if "bookmarked" in changes:
            if type(changes["bookmarked"]) is not bool:
                raise ValueError("Expected a bookmark flag")
            self.db.execute(
                "UPDATE posts SET bookmarked=?,local_save=1 WHERE id=?",
                (changes["bookmarked"], pid),
            )
        if "note" in changes:
            self.db.execute(
                "UPDATE posts SET note=? WHERE id=?",
                (short(changes["note"], 4000), pid),
            )
        manual = json.loads(row["manual"])
        if "toolAliases" in changes:
            aliases = changes["toolAliases"]
            if aliases is None:
                manual.pop("toolAliases", None)
            else:
                if not isinstance(aliases, dict) or not 1 <= len(aliases) <= 6:
                    raise ValueError("Expected source names and archive labels")
                for src, label in aliases.items():
                    if (
                        not mentioned([src], row["body"])
                        or not isinstance(label, str)
                        or not label.strip()
                        or len(label) > 80
                    ):
                        raise ValueError("Check the original tool name and label")
                manual["toolAliases"] = {key(k): short(v) for k, v in aliases.items()}
        if any(
            k in changes and manual.get(k) != changes[k] for k in ("finding", "caveat")
        ):
            manual.pop("take", None)
        for k in OVERRIDES:
            if k not in changes:
                continue
            value = changes[k]
            if value is None:
                manual.pop(k, None)
            elif k == "topics":
                labels = names(value)
                if not 1 <= len(labels) <= 2:
                    raise ValueError("Keep one or two distinct topics")
                manual[k] = labels
            elif k == "category" and not key(value):
                raise ValueError("A category is required")
            else:
                manual[k] = short(value, 100 if k == "category" else 700)
        self.db.execute(
            "UPDATE posts SET manual=? WHERE id=?", (json.dumps(manual), pid)
        )
        self._project(pid)
        return self._post(self._row(pid))

    @transaction
    def save_answer(self, job, duration):
        # Only the host's published result is eligible. No snapshots of post
        # text or private annotations are stored alongside the answer.
        if not re.fullmatch(r"[0-9]{1,3}\.\ds", duration):
            raise ValueError("Invalid elapsed time")
        inserted = self.db.execute(
            "INSERT INTO answers VALUES(?,?,?,?,?,?) ON CONFLICT(token) DO NOTHING",
            (
                job.token,
                job.question,
                json.dumps(job.scope),
                json.dumps(job.result),
                duration,
                int(time.time()),
            ),
        ).rowcount
        if inserted:
            self.db.executemany(
                """INSERT INTO answer_sources VALUES(?,?,(SELECT id FROM posts WHERE id=?
                AND NOT EXISTS (SELECT 1 FROM tombstones WHERE id=posts.id AND removed_rev>?)))""",
                [
                    (job.token, i, pid, job.revision)
                    for i, pid in enumerate(job.sources)
                ],
            )
            self._tick()
        return job.token

    def _history(self, token, offset):
        revision = self._prefs()["revision"]
        if token is None:
            rows = self.db.execute(
                """
                SELECT a.token,question,duration,saved,count(*)-count(pid) missing
                FROM answers a JOIN answer_sources s ON a.token=s.token
                GROUP BY a.token ORDER BY saved DESC,a.rowid DESC LIMIT 31 OFFSET ?
            """,
                (offset,),
            ).fetchall()
            return dict(
                revision=revision,
                items=[dict(r) for r in rows[:30]],
                more=len(rows) > 30,
            )
        row = self.db.execute(
            "SELECT * FROM answers WHERE token=?", (token,)
        ).fetchone()
        if not row:
            return None
        reports = []
        for ref in self.db.execute(
            "SELECT pid FROM answer_sources WHERE token=? ORDER BY idx", (token,)
        ):
            p = self._post(self._row(ref["pid"]), private=False)
            reports.append(
                dict(post=p, text=(p["finding"] or p["body"][:180]) if p else "")
            )
        return dict(
            json.loads(row["payload"]),
            reports=reports,
            revision=revision,
            question=row["question"],
            scope=json.loads(row["selection"]),
            duration=row["duration"],
            missing=sum(r["post"] is None for r in reports),
        )

    def _remove_many(self, req):
        ids = req["ids"]
        if (
            not isinstance(ids, list)
            or not 1 <= len(ids) <= 30
            or any(not isinstance(i, str) or not NORMAL_ID.fullmatch(i) for i in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError("Invalid selection")
        slots = ",".join("?" for _ in ids)
        rows = self.db.execute(
            f"SELECT id,bookmarked,note,body,handle,coalesce((SELECT removed_rev FROM tombstones WHERE tombstones.id=posts.id),-1) FROM posts WHERE id IN ({slots}) ORDER BY id",
            ids,
        ).fetchall()
        if len(rows) != len(ids):
            return {"changed": True}
        answers = [
            r[0]
            for r in self.db.execute(
                f"SELECT DISTINCT token FROM answer_sources WHERE pid IN ({slots}) ORDER BY token",
                ids,
            )
        ]
        signature = hashlib.sha256(
            json.dumps(([tuple(r) for r in rows], answers)).encode()
        ).hexdigest()
        if req["action"] == "previewDelete":
            return dict(
                signature=signature,
                bookmarks=sum(r["bookmarked"] for r in rows),
                notes=sum(bool(r["note"]) for r in rows),
                answers=len(answers),
            )
        if req.get("signature") != signature:
            return {"changed": True}
        self._mark_removed(ids)
        groups = entities.families(self.db, ids)
        lost = languages.anchors(self.db, ids)
        self.db.execute(f"DELETE FROM posts WHERE id IN ({slots})", ids)
        pitches.drop_orphan_claims(self)
        self._refresh_languages(lost)
        entities.reassess(self.db, groups)
        return {"removed": len(ids)}

    @transaction
    def handle(self, req):
        action = req["action"]
        pid = str(req.get("id", ""))
        now = int(time.time())
        if action == "savedRevision":
            return self._prefs()["revision"]
        if action == "savedAnswers":
            return self._history(None, max(0, int(req.get("offset", 0))))
        if action == "savedAnswer":
            return self._history(req["token"], 0)
        if action == "removeAnswer":
            self.db.execute("DELETE FROM answers WHERE token=?", (req["token"],))
            self._tick()
            return True
        if action in ("previewDelete", "deleteMany"):
            return self._remove_many(req)
        if action == "capture":
            return self._capture(req["post"])
        if action == "resave":
            return self._resave(req)
        if action == "reanalyze":
            if self.demo or not self._prefs()["enabled"]:
                raise ValueError("Enable Flint analysis in Privacy & capture first.")
            row = self._row(pid)
            if not row:
                raise ValueError("This post is no longer saved.")
            if row["status"] in ("ready", "failed"):
                # Keep the last extraction available until the replacement succeeds.
                self.db.execute(
                    "UPDATE posts SET status='pending',rev=? WHERE id=?",
                    (self._tick(), pid),
                )
            return True
        if action == "panel":
            return self._panel(pid, now, req.get("tool"))
        if action == "addInspectedTool":
            self.db.execute("BEGIN IMMEDIATE")
            row = self._row(pid)
            if not row or row["status"] != "ready":
                return {"changed": True}
            post = self._post(row)
            if req.get("toolRevision") != self._tool_revision(row, post):
                return {"changed": True}
            mention, label = req.get("mention"), req.get("label", "")
            if any(not isinstance(v, str) or len(v) > 80 for v in (mention, label)):
                return {"invalid": True}
            literal = mentioned([short(mention)], post["body"])
            if not literal:
                return {"invalid": True}
            source = key(literal[0])
            name = short(label) or short(mention)
            aliases = post["toolAliases"]
            if (
                source in aliases
                or source in map(key, post["sourceTools"])
                or key(name) in map(key, post["tools"])
            ):
                return {"duplicate": True}
            if len(aliases) >= 6:
                return {"limit": True}
            self._edit(pid, {"toolAliases": {**aliases, source: name}})
            self._tick()
            return {"saved": True, "tool": name}
        if action == "overview":
            return self._overview(now)
        if action == "search":
            return self._search(req, now)
        if action == "get":
            return self._post(self._row(pid))
        if action == "pitch":
            return pitches.pitch(self, pid, detail=True)
        if action == "pitchEdit":
            return pitches.edit(self, req)
        if action == "edit":
            post = self._edit(pid, req["changes"])
            self._tick()
            return post
        if action == "delete":
            if not NORMAL_ID.fullmatch(pid):
                raise ValueError("Invalid source ID")
            self._mark_removed([pid])
            groups = entities.families(self.db, [pid])
            lost = languages.anchors(self.db, [pid])
            self.db.execute("DELETE FROM posts WHERE id=?", (pid,))
            pitches.drop_orphan_claims(self)
            self._refresh_languages(lost)
            entities.reassess(self.db, groups)
            return True
        if action == "settings":
            if "enabled" in req:
                if type(req["enabled"]) is not bool:
                    raise ValueError("Expected an inference flag")
                self.db.execute("UPDATE prefs SET enabled=?", (req["enabled"],))
                if not req["enabled"]:
                    self._retry(("running",))
            if "retention" in req:
                days = req["retention"]
                if type(days) is not int or not 1 <= days <= 3650:
                    raise ValueError("Retention must be between 1 and 3650 days")
                self.db.execute("UPDATE prefs SET retention=?", (days,))
                self._prune(now)
            self._tick()
            return True
        raise ValueError("Unknown archive action")
