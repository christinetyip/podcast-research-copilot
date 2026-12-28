"""One explicit local migration. No startup hook. No source text in progress reports."""

import argparse
import hashlib
import json
import os
import sqlite3
from collections import Counter
from pathlib import Path

from copilot import pitches
from copilot.store import Store

KEEP = (
    "id",
    "handle",
    "author",
    "body",
    "published",
    "seen",
    "read",
    "inspected",
    "bookmarked",
    "local_save",
    "note",
    "kept",
)


def fingerprint(row):
    return hashlib.sha256(
        json.dumps(
            [row[k] for k in ("body", "handle", "author", "published", "manual")]
        ).encode()
    ).hexdigest()


def manual(row):
    return json.dumps(
        {
            k: v
            for k, v in json.loads(row["manual"]).items()
            if k in ("finding", "caveat", "toolAliases", "take")
        }
    )


def readonly(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def backup(source, path):
    with path.open("xb"):
        pass
    path.chmod(0o600)
    destination = sqlite3.connect(path)
    try:
        source.backup(destination)
        if destination.execute("pragma quick_check").fetchone()[0] != "ok":
            raise ValueError("Snapshot invalid")
    finally:
        destination.close()


def prepare(source, home, version):
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    dest = home / "archive.sqlite"
    if dest.exists():
        raise FileExistsError("Refusing to overwrite an existing personal archive")
    snap = home / "original-backup.sqlite"
    backup(source, snap)
    staging = home / "migration.sqlite"
    original = readonly(snap)
    backup(original, staging)
    db = sqlite3.connect(staging)
    db.row_factory = sqlite3.Row
    if (
        db.execute("select demo from prefs").fetchone()[0]
        or db.execute("select 1 from sqlite_master where name='pitch'").fetchone()
    ):
        raise ValueError("Expected original personal database")
    with db:
        db.execute(
            "CREATE TABLE import_run(version TEXT, enabled INTEGER, done INTEGER)"
        )
        db.execute("INSERT INTO import_run SELECT ?,enabled,0 FROM prefs", (version,))
        db.execute("UPDATE prefs SET enabled=0")
        db.execute(
            "CREATE TABLE imported(id TEXT PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE, signature TEXT, attempted INTEGER DEFAULT 0)"
        )
        for table in ("links", "custom", "tool_identity", "language_spans"):
            db.execute("DELETE FROM " + table)
        for row in original.execute("select * from posts"):
            db.execute(
                "INSERT INTO imported(id,signature) VALUES (?,?)",
                (row["id"], fingerprint(row)),
            )
            db.execute(
                """UPDATE posts SET status='pending',machine='{}',manual=?,product='',subject='',words='',tokens='',vector=NULL WHERE id=?""",
                (manual(row), row["id"]),
            )
    db.execute("VACUUM")
    db.close()
    original.close()
    store = Store(staging)
    with store.db:
        for (pid,) in store.db.execute("SELECT id FROM posts").fetchall():
            store._project(pid)
    store.close()
    os.link(staging, dest)
    staging.unlink()


def reconcile(source, store):
    """Only update existing members. A removed row is never copied back."""
    src = {r["id"]: r for r in source.execute("SELECT * FROM posts")}
    for row in store.db.execute(
        "SELECT p.*,signature FROM posts p JOIN imported USING(id)"
    ).fetchall():
        pid = row["id"]
        r = src.get(pid)
        if (
            r is None
            or r["handle"] != row["handle"]
            or r["published"] != row["published"]
        ):
            store.handle(dict(action="delete", id=pid))
            continue
        changed = fingerprint(r) != row["signature"]
        if changed or any(r[k] != row[k] for k in KEEP):
            with store.db:
                store.db.execute(
                    "UPDATE posts SET "
                    + ",".join(k + "=?" for k in KEEP[1:])
                    + ",manual=? WHERE id=?",
                    (*[r[k] for k in KEEP[1:]], manual(r), pid),
                )
                if changed:
                    store.db.execute(
                        "UPDATE imported SET signature=?,attempted=0 WHERE id=?",
                        (fingerprint(r), pid),
                    )
                    store.db.execute("DELETE FROM contribution WHERE id=?", (pid,))
                    pitches.drop_orphan_claims(store)
                    store.db.execute(
                        "UPDATE posts SET machine='{}',status='pending',vector=NULL,rev=? WHERE id=?",
                        (store._tick(), pid),
                    )
                store._project(pid)
    return src


def run(source, home, version, assess, retry=False):
    path = home / "archive.sqlite"
    if not path.is_file():
        raise ValueError("Prepare first")
    store = Store(path)
    db = store.db
    try:
        v, enabled, done = db.execute("SELECT * FROM import_run").fetchone()
        if v != version:
            raise ValueError("Prompt or catalogue changed since snapshot")
        if done:
            return report(store, source)
        if retry:
            with db:
                db.execute(
                    "UPDATE posts SET status='pending' WHERE status='failed' AND id IN (SELECT id FROM imported)"
                )
        reconcile(source, store)
        progress = 0
        while True:
            job = db.execute("""SELECT p.*,signature FROM posts p JOIN imported USING(id)
                WHERE status='pending' ORDER BY published,p.id LIMIT 1""").fetchone()
            if not job:
                reconcile(source, store)
                if db.execute(
                    "select 1 from posts join imported using(id) where status='pending'"
                ).fetchone():
                    continue
                break
            pid = job["id"]
            candidates = store.pitch_candidates(job["body"], pid)
            current = source.execute(
                "SELECT * FROM posts WHERE id=?", (pid,)
            ).fetchone()
            if current is None or fingerprint(current) != job["signature"]:
                reconcile(source, store)
                continue
            with db:
                db.execute(
                    "UPDATE imported SET attempted=attempted+1 WHERE id=?", (pid,)
                )
            try:
                result = assess(job["body"], candidates)
            except (ValueError, TypeError, KeyError, IndexError):
                result = None
            if source.execute("PRAGMA data_version").fetchone()[0] != 1:
                reconcile(source, store)
            row = store._row(pid)
            if not row or row["rev"] != job["rev"]:
                continue
            try:
                if not result:
                    raise ValueError("No decision")
                with db:
                    db.execute("UPDATE posts SET status='running' WHERE id=?", (pid,))
                    if not store.finish(dict(job), result):
                        raise ValueError("Source changed")
            except (ValueError, TypeError, KeyError, IndexError):
                with db:
                    db.execute("UPDATE posts SET status='failed' WHERE id=?", (pid,))
            progress += 1
            if progress % 10 == 0:
                print(
                    "Checked",
                    progress,
                    "this pass",
                    dict(
                        db.execute("SELECT status,count(*) FROM posts GROUP BY status")
                    ),
                    flush=True,
                )
        if not db.execute(
            "SELECT 1 FROM posts JOIN imported USING(id) WHERE status!='ready'"
        ).fetchone():
            with db:
                db.execute("UPDATE import_run SET done=1")
                db.execute("UPDATE prefs SET enabled=?", (enabled,))
        return report(store, source)
    finally:
        store.close()


def report(store, source):
    db = store.db
    src = {r["id"]: r for r in source.execute("SELECT * FROM posts")}
    rows = db.execute("select p.* from posts p join imported using(id)").fetchall()
    stats = Counter()
    for r in rows:
        other = src.get(r["id"])
        if (
            not other
            or any(other[k] != r[k] for k in KEEP)
            or json.loads(manual(other)) != json.loads(r["manual"])
        ):
            raise ValueError("Source reconciliation required")
        d = store._post(r)["editorial"]
        stats[d.get("action") or r["status"]] += 1
    assert not db.execute(
        "SELECT 1 FROM links WHERE kind NOT IN ('tool','category')"
    ).fetchone()
    assert not db.execute("pragma foreign_key_check").fetchall()
    assert db.execute("pragma quick_check").fetchone()[0] == "ok"
    return dict(
        source=len(src),
        retained=len(rows),
        answers=db.execute("select count(*) from answers").fetchone()[0],
        status=dict(
            db.execute(
                "SELECT status,count(*) FROM posts JOIN imported USING(id) GROUP BY status"
            )
        ),
        decisions=dict(stats),
        pitches=len(store.handle(dict(action="overview"))["pitches"]),
    )


def version():
    return hashlib.sha256(
        b"".join(
            Path(__file__).with_name(f).read_bytes()
            for f in ("editorial.py", "catalogue.py")
        )
        + Path(
            os.environ.get(
                "PODCAST_CATALOGUE", Path(__file__).with_name("episodes.json")
            )
        ).read_bytes()
    ).hexdigest()


if __name__ == "__main__":
    from copilot.editorial import extract
    from copilot.inference import session

    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("mode", choices=("prepare", "run", "retry"))
    args = parser.parse_args()
    src = readonly(args.source)
    if args.mode == "prepare":
        prepare(src, args.destination, version())
    else:
        with session() as client:
            print(
                run(
                    src,
                    args.destination,
                    version(),
                    lambda b, c: extract(client, b, c),
                    args.mode == "retry",
                )
            )
