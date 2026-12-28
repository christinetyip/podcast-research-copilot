"""Private archive tests with generated pixels only, never X or a real GPU."""

import base64
import io
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from copilot import portraits
from copilot.inference import Engine
from host import Archive

from .test_store import extraction, source


def image(color="teal"):
    out = io.BytesIO()
    Image.new("RGB", (91, 105), color).save(out, "PNG")
    return out.getvalue()


def sample(i=1, **fields):
    now = int(time.time())
    post = source(
        i,
        seen=now,
        published=now - 20,
        author="A Writer",
        handle="writer",
        keep=True,
        inspected=True,
        photo="1234/a.png",
        photoMs=now * 1000,
    )
    return dict(post, **fields)


class Photos(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.sqlite"
        self.engine = Engine()
        self.engine.client = object()
        self.a = Archive(self.path, False, self.engine)
        self.store = self.a.store
        self.addCleanup(self.store.close)
        self.store.handle(dict(action="settings", enabled=True))
        self.pool = self.a.portraits
        self.calls = []
        self.pool.fetch = lambda path: self.calls.append(path) or image()
        self.stop = threading.Event()

    def save(self, i=1, **fields):
        return self.a.dispatch(
            dict(action="capture", post=sample(i, **fields), receipt=True)
        )

    def read(self, *ids):
        return self.a.dispatch(dict(action="portraits", ids=list(map(str, ids))))

    def count(self):
        return self.store.db.execute("SELECT COUNT(*) FROM thumbnails").fetchone()[0]

    def process(self):
        while not self.pool.queue.empty():
            job = self.pool.queue.get_nowait()
            self.pool.process(*job, self.stop)
            self.pool.pending.discard(job)
            self.pool.queue.task_done()

    def test_only_saved_intentional_posts_schedule_photos(self):
        self.assertTrue(
            self.a.dispatch(dict(action="preview", token="a", post=sample()))
        )
        self.a.dispatch(dict(action="cancelPreview", token="a"))
        self.assertIsNone(self.store._row("1"))
        self.save(2, keep=False, inspected=False)
        self.save(3, keep=False)
        self.save(4, photo="https://invalid.example/photo.png")
        self.save(5, photo="../../other.jpg")
        self.save(6, photo=["nonstring"])
        self.save(7, photoMs="invalid")
        with self.assertRaises(ValueError):
            self.save(8, body="")
        self.assertTrue(self.pool.queue.empty())
        self.assertEqual(self.count(), 0)
        self.assertTrue(self.save()["saved"])
        self.save()
        self.assertEqual(self.pool.queue.qsize(), 1)
        self.a.dispatch(dict(action="delete", id="1"))
        self.assertFalse(self.save()["saved"])
        self.process()
        self.assertFalse(self.calls)
        self.assertFalse(self.read(1))

    def test_shared_refs_reuse_persist_offline_and_purge(self):
        self.save(1)
        self.save(2)
        self.process()
        self.save(3)
        self.assertTrue(self.pool.queue.empty())
        self.assertEqual(self.calls, ["1234/a.png"])
        self.save(4, photo="222/duplicate.png")
        self.process()
        self.assertEqual(self.count(), 1)
        photos = self.read(1, 2, 3, 4)
        self.assertEqual(len(photos), 4)
        self.assertEqual(len(set(photos.values())), 1)
        with Image.open(io.BytesIO(base64.b64decode(photos["1"]))) as decoded:
            self.assertEqual((decoded.format, decoded.size), ("JPEG", (64, 64)))
            self.assertFalse(decoded.getexif())
        offline = Archive(self.path, False, None)
        try:
            self.assertEqual(
                offline.dispatch(dict(action="portraits", ids=list(photos))), photos
            )
            self.assertTrue(offline.portraits.queue.empty())
        finally:
            offline.store.close()
        for i in photos:
            self.assertEqual(self.count(), 1)
            self.a.dispatch(dict(action="delete", id=i))
            self.assertNotIn(i, self.read(i))
        self.assertEqual(self.count(), 0)

    def test_identity_matching_and_newer_observation(self):
        self.save(1, photo=None)
        self.save(2, photo=None, handle="other")
        self.save(3, photo=None, author="Another Writer")
        self.save(4, photoMs=100)
        self.process()
        first = self.read(1, 2, 3, 4)
        self.assertEqual(set(first), {"1", "4"})
        self.pool.fetch = lambda _: image("red")
        self.save(5, photo="456/b.jpg", photoMs=200)
        self.process()
        second = self.read(1, 4, 5)
        self.assertEqual(second["1"], second["5"])
        self.assertNotEqual(second["1"], second["4"])
        self.assertEqual(second["4"], first["4"])
        self.save(4, photo="456/b.jpg", photoMs=300)
        self.save(4, photoMs=150)
        self.assertEqual(self.read(4)["4"], second["5"])
        self.assertEqual(self.count(), 1)
        self.assertTrue(self.pool.queue.empty())

    def test_removed_and_readded_during_fetch(self):
        self.save()
        job = self.pool.queue.get_nowait()

        def race(path):
            self.a.dispatch(dict(action="delete", id="1"))
            time.sleep(0.005)
            self.assertTrue(
                self.a.dispatch(
                    dict(
                        action="capture",
                        receipt=True,
                        gestureMs=int(time.time() * 1000),
                        post=sample(),
                    )
                )["saved"]
            )
            return image("red")

        self.pool.fetch = race
        self.assertFalse(self.pool.process(*job, self.stop))
        self.assertFalse(self.read(1))
        self.assertEqual(self.count(), 0)
        self.pool.fetch = lambda _: image("blue")
        self.process()
        self.assertEqual(
            base64.b64decode(self.read(1)["1"]), portraits.thumbnail(image("blue"))
        )

    def test_offline_retry_and_inference_isolation(self):
        release = threading.Event()
        entered = threading.Event()

        def blocked(_):
            entered.set()
            if not release.wait(5):
                raise TimeoutError()
            raise OSError("offline")

        self.pool.fetch = blocked
        worker = self.pool.start(self.stop)
        try:
            self.assertTrue(self.save()["saved"])
            self.assertTrue(entered.wait(2))
            self.assertTrue(self.save(2)["saved"])
            job = self.store.claim("1")
            self.assertEqual(set(job), {"id", "body", "rev"})
            self.assertTrue(self.store.finish(job, extraction()))
            self.assertEqual(
                self.a.dispatch(dict(action="panel", id="1"))["post"]["status"], "ready"
            )
            self.assertFalse(self.read(1, 2))
            self.assertEqual(self.pool.queue.unfinished_tasks, 2)
            release.set()
            self.pool.queue.join()
            self.assertFalse(self.read(1, 2))
            self.pool.fetch = lambda _: image()
            self.save()
            self.pool.queue.join()
            self.assertTrue(self.read(1, 2))
            for req in [dict(action="get", id="1"), dict(action="search", q="")]:
                data = str(self.a.dispatch(req))
                self.assertNotIn("1234/a.png", data)
                self.assertNotIn(self.read(1)["1"], data)
        finally:
            release.set()
            self.stop.set()
            worker.join(2)
        self.assertFalse(worker.is_alive())

    def test_reject_redirect_and_untrusted_inputs(self):
        with patch("copilot.portraits.http.client.HTTPSConnection") as http:
            with self.assertRaises(ValueError):
                portraits.download("1/b.png?x=3")
            http.assert_not_called()
            res = http.return_value.getresponse.return_value.__enter__.return_value
            res.status = 302
            with self.assertRaises(ValueError):
                portraits.download("123/a.jpg")
            http.assert_called_once_with("pbs.twimg.com", timeout=4)
            http.return_value.request.assert_called_once_with(
                "GET", "/profile_images/123/a.jpg"
            )
            res.read.assert_not_called()
        for raw in (b"", b"z" * (portraits.LIMIT + 1), b"<svg/>"):
            with self.assertRaises((ValueError, OSError)):
                portraits.thumbnail(raw)
