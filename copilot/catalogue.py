"""Small, user-refreshable, offline show index. No network or generated episode claims."""

import argparse
import json
import os
import re
from functools import lru_cache
from pathlib import Path

SAMPLE = Path(__file__).with_name("episodes.json")
FIELDS = ("practices", "questions", "findings", "open")
STOP = set(
    "the this with for and our are does did some every more can into your how when from was coding agent agents use using used could would tools work make about where what should than code run new get time under has had first before after tested tests test while better they which also very now".split()
)


def terms(text):
    return {
        w.removesuffix("s")
        for w in re.findall(r"[a-z][a-z0-9-]{2,}", text.casefold())
        if w not in STOP
    }


def read(path):
    records = json.loads(path.read_text())
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise ValueError("Expected a list of episode records")
    seen = set()
    for r in records:
        if (
            not re.fullmatch(r"EP\d{2,4}", r["id"])
            or r["id"] in seen
            or not re.fullmatch(r"https://youtu\.be/[A-Za-z0-9_-]{11}", r["url"])
            or not isinstance(r["title"], str)
            or not 1 <= len(r["title"]) <= 180
        ):
            raise ValueError("Check episode identity, title and YouTube ID")
        seen.add(r["id"])
        for k in FIELDS:
            values = r.get(k, [])
            if not isinstance(values, list) or any(
                not isinstance(v, str) or not 1 <= len(v) <= 220 for v in values
            ):
                raise ValueError("Passages must be short, reviewed strings")
    return records


@lru_cache(maxsize=3)
def index(path, _mtime_ns):
    """Include the file timestamp in the cache key so local edits take effect."""
    return tuple(
        (terms(p), r, p) for r in read(path) for k in FIELDS for p in r.get(k, [])
    )


def match(text):
    try:
        home = os.environ.get("PODCAST_HOME")
        local = Path(home, "episodes.json") if home else None
        path = Path(
            os.environ.get(
                "PODCAST_CATALOGUE", local if local and local.is_file() else SAMPLE
            )
        )
        rows = index(path, path.stat().st_mtime_ns)
    except (OSError, ValueError, TypeError, KeyError):
        return None
    query = terms(text)
    best = {}
    for words, r, p in rows:
        overlap = words & query
        if len(overlap) < 2 or not (
            overlap
            - {
                "memory",
                "context",
                "system",
                "problem",
                "performance",
                "project",
                "software",
                "application",
                "local",
                "user",
                "example",
                "faster",
            }
        ):
            continue
        score = len(overlap) / max(len(words), 4) ** 0.5
        if score >= 0.63 and score > best.get(r["id"], (0,))[0]:
            best[r["id"]] = (
                score,
                dict(id=r["id"], title=r["title"], url=r["url"], passage=p),
            )
    hits = sorted(best.values(), key=lambda x: -x[0])
    if not hits or len(hits) > 1 and hits[0][0] - hits[1][0] < 0.06:
        return None
    return hits[0][1]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Check a local edited episode catalogue and preview lookup."
    )
    parser.add_argument("path", type=Path)
    parser.add_argument("--query")
    opts = parser.parse_args()
    print(len(read(opts.path)), "episodes verified structurally")
    if opts.query:
        os.environ["PODCAST_CATALOGUE"] = str(opts.path)
        print(match(opts.query))
