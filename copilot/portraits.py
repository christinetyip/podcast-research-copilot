"""Small, optional, local X portraits. Only confirmed captures schedule work."""

import base64
import hashlib
import http.client
import io
import queue
import re
import threading

PATH = re.compile(r"[0-9]{1,24}/[A-Za-z0-9_-]{1,120}\.(?:jpg|jpeg|png|webp)")
LIMIT = 512 * 1024


def install(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS thumbnails(
            digest TEXT PRIMARY KEY, jpeg BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS post_photos(
            id TEXT PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE,
            path TEXT NOT NULL, stamp INTEGER NOT NULL, observed INTEGER NOT NULL,
            digest TEXT REFERENCES thumbnails(digest));
        CREATE INDEX IF NOT EXISTS photo_path ON post_photos(path,digest);
        CREATE INDEX IF NOT EXISTS photo_digest ON post_photos(digest);
        CREATE INDEX IF NOT EXISTS photo_author ON posts(handle COLLATE NOCASE,author);
        CREATE TRIGGER IF NOT EXISTS discard_thumbnail AFTER DELETE ON post_photos
        WHEN OLD.digest IS NOT NULL BEGIN
            DELETE FROM thumbnails WHERE digest=OLD.digest AND NOT EXISTS
                (SELECT 1 FROM post_photos WHERE digest=OLD.digest);
        END;
    """)


def observe(db, post, stamp):
    """Call inside the capture transaction. Never look up or fetch by handle."""
    path = post.get("photo")
    if not (
        post.get("inspected") is True
        and post.get("keep") is True
        and isinstance(path, str)
        and PATH.fullmatch(path)
    ):
        return
    pid = post["id"]
    observed = post.get("photoMs") or int(post.get("seen", 0)) * 1000
    if type(observed) is not int or not 0 <= observed < 2**63:
        return
    old = db.execute(
        "SELECT path,observed FROM post_photos WHERE id=?", (pid,)
    ).fetchone()
    if old:
        if old["observed"] > observed:
            return
        if old["path"] == path:
            db.execute("UPDATE post_photos SET observed=? WHERE id=?", (observed, pid))
            return
        db.execute("DELETE FROM post_photos WHERE id=?", (pid,))
    db.execute(
        """INSERT INTO post_photos VALUES(?,?,?,?,
        (SELECT digest FROM post_photos WHERE path=? AND digest IS NOT NULL LIMIT 1))""",
        (pid, path, stamp, observed, path),
    )


def read(db, ids):
    """Prefer the captured portrait. Resolve missing historical photos at read time."""
    if not isinstance(ids, list) or len(ids) > 48:
        raise ValueError("Invalid portrait batch")
    out = {}
    for pid in dict.fromkeys(ids):
        row = db.execute(
            """SELECT jpeg FROM thumbnails WHERE digest=coalesce(
            (SELECT digest FROM post_photos WHERE id=?),
            (SELECT f.digest FROM posts p JOIN posts peer
              ON peer.handle=p.handle COLLATE NOCASE AND peer.author=p.author
              JOIN post_photos f ON f.id=peer.id
             WHERE p.id=? AND p.author<>'' AND f.digest IS NOT NULL
             ORDER BY f.observed DESC,f.stamp DESC LIMIT 1))""",
            (pid, pid),
        ).fetchone()
        if row:
            out[pid] = base64.b64encode(row[0]).decode("ascii")
    return out


def download(path):
    if not PATH.fullmatch(path):
        raise ValueError("Invalid photo path")
    # No redirect following, cookies, profile lookups or post metadata.
    conn = http.client.HTTPSConnection("pbs.twimg.com", timeout=4)
    try:
        conn.request("GET", "/profile_images/" + path)
        with conn.getresponse() as res:
            if res.status != 200 or (res.length or 0) > LIMIT:
                raise ValueError("Photo unavailable")
            return res.read(LIMIT + 1)
    finally:
        conn.close()


def thumbnail(raw):
    from PIL import Image, ImageOps

    if not 0 < len(raw) <= LIMIT:
        raise ValueError("Invalid image length")
    with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as img:
        if max(img.size) > 2048:
            raise ValueError("Oversized photo")
        thumb = ImageOps.fit(
            ImageOps.exif_transpose(img).convert("RGBA"),
            (64, 64),
            method=Image.Resampling.LANCZOS,
        )
        clean = Image.new("RGB", (64, 64), "white")
        clean.paste(thumb, mask=thumb.getchannel("A"))
        output = io.BytesIO()
        clean.save(output, "JPEG", quality=84)
        return output.getvalue()


class Portraits:
    """One bounded worker, independent of inference. Only live references can publish."""

    def __init__(self, store, fetch=None):
        self.store = store
        self.fetch = fetch or download
        self.queue = queue.Queue(maxsize=128)
        self.pending = set()

    def offer(self, post):
        # Called with the archive lock after SQLite has confirmed the save.
        path = post.get("photo")
        if not (
            post.get("inspected") is True
            and post.get("keep") is True
            and isinstance(path, str)
            and PATH.fullmatch(path)
        ):
            return
        row = self.store.db.execute(
            """SELECT stamp FROM post_photos
            WHERE id=? AND path=? AND digest IS NULL""",
            (post["id"], path),
        ).fetchone()
        if not row:
            return
        job = (path, row[0])
        if job not in self.pending:
            try:
                self.queue.put_nowait(job)
                self.pending.add(job)
            except queue.Full:
                pass  # The next deliberate inspection may retry.

    def start(self, done, notify=None):
        def run():
            while not done.is_set():
                try:
                    job = self.queue.get(timeout=1)
                except queue.Empty:
                    continue
                try:
                    if self.process(*job, done) and notify:
                        notify()
                except Exception:
                    # Missing, offline or undecodable images use initials.
                    pass
                finally:
                    with self.store.lock:
                        self.pending.discard(job)
                    self.queue.task_done()

        thread = threading.Thread(target=run, name="local-portraits", daemon=True)
        thread.start()
        return thread

    def process(self, path, stamp, done):
        db = self.store.db

        def current():
            return db.execute(
                """SELECT 1 FROM post_photos
                WHERE path=? AND stamp=? AND digest IS NULL""",
                (path, stamp),
            ).fetchone()

        with self.store.lock:
            if done.is_set() or not current():
                return
        jpeg = thumbnail(self.fetch(path))
        digest = hashlib.sha256(jpeg).hexdigest()
        with self.store.lock, db:
            db.execute("BEGIN IMMEDIATE")
            if done.is_set() or not current():
                return
            db.execute("INSERT OR IGNORE INTO thumbnails VALUES(?,?)", (digest, jpeg))
            db.execute(
                "UPDATE post_photos SET digest=? WHERE path=? AND digest IS NULL",
                (digest, path),
            )
        return True
