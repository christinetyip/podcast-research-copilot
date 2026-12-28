"""Package an explicit list of recorded public post IDs as one offline HTML file.

The output contains real post text. Review locally before sharing. Only the
allowlisted public fields and machine output can reach the renderer.
"""

import argparse
import base64
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from copilot import pitches
from copilot.store import Store

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "extension"


class Snapshot:
    """Reuse the product's read projection without initializing a writable Store."""

    def __init__(self, db):
        self.db = db

    _post = Store._post


def take(obj, fields):
    return {k: obj[k] for k in fields.split() if isinstance(obj.get(k), str)}


def collect(db, ids):
    db.row_factory = sqlite3.Row
    db.execute("BEGIN")
    snapshot = Snapshot(db)
    rows = []
    for pid in dict.fromkeys(ids):
        row = db.execute(
            """
          SELECT p.*,c.pitch,c.decision,
          (SELECT jpeg FROM thumbnails t JOIN post_photos f USING(digest)
             JOIN posts q ON f.id=q.id WHERE q.handle=p.handle AND q.author=p.author
             ORDER BY f.observed DESC LIMIT 1) cached_jpeg
          FROM posts p JOIN contribution c ON c.id=p.id JOIN pitch g ON c.pitch=g.id
          WHERE p.id=? AND p.status='ready' AND NOT g.dismissed AND p.note=''
            AND p.manual='{}' AND g.title='' AND c.decision IN ('creates','strengthens','challenges')
        """,
            (pid,),
        ).fetchone()
        if not row or not re.fullmatch(r"\d{16,20}", pid):
            raise ValueError(
                "Selection includes a missing, edited or ineligible source"
            )
        m = json.loads(row["machine"])
        if m.get("origin") != "live" or not re.fullmatch(
            r"\w{1,15}", row["handle"], re.ASCII
        ):
            raise ValueError("Not a recorded result")
        editorial = take(
            m, "category secondary question evidence addition experiment kind challenge"
        )
        projected = snapshot._post(row, private=False)
        editorial["kind"] = projected["kind"]
        editorial["action"] = row["decision"]
        if m.get("episode"):
            ep = take(m["episode"], "id title passage url")
            if re.match(
                r"^https://(?:www\.)?(?:superlinear\.fm|youtube\.com|youtu\.be)/",
                ep.get("url", ""),
            ):
                editorial["episode"] = ep
        post = take(dict(row), "id author handle body")
        post.update(
            published=row["published"],
            status="ready",
            origin="recorded",
            editorial=editorial,
            kind=projected["kind"],
            weight=pitches.WEIGHT.get(projected["kind"], 1),
            pitchId=row["pitch"],
            finding=projected["finding"] or m.get("evidence", ""),
            caveat=projected["caveat"] or m.get("challenge", ""),
            tools=projected["tools"],
        )
        if row["cached_jpeg"]:
            post["thumbnail"] = base64.b64encode(row["cached_jpeg"]).decode("ascii")
        rows.append(post)
    if not rows or any(
        p["pitchId"]
        not in {q["pitchId"] for q in rows if q["editorial"]["action"] == "creates"}
        for p in rows
    ):
        raise ValueError("Select the opening report for each pitch")
    return rows


def encode(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":")).replace(
        "<", r"\u003c"
    )


def resource(name):
    kind = "font/woff2" if name.endswith(".woff2") else "image/png"
    return (
        "data:"
        + kind
        + ";base64,"
        + base64.b64encode((EXT / name).read_bytes()).decode()
    )


def add_media(rows, directory):
    """Only attach reviewed local post media, never surrounding page content."""
    for row in rows:
        for ext, mime in (
            ("png", "image/png"),
            ("webm", "video/webm"),
            ("mp4", "video/mp4"),
        ):
            path = directory / (row["id"] + "." + ext)
            if path.is_file() and not path.is_symlink():
                data = base64.b64encode(path.read_bytes()).decode("ascii")
                row.setdefault("media", []).append("data:" + mime + ";base64," + data)
                if ext == "png":
                    break


def bundle(rows, *, synthetic=False):
    def template(name):
        html = (EXT / (name + ".html")).read_text()
        css = (EXT / ("archive.css" if name == "index" else "feed.css")).read_text()
        html = re.sub(r" *<script defer.*?</script>\n", "", html)
        html = re.sub(
            r'<link rel="stylesheet".*?>', lambda _: "<style>" + css + "</style>", html
        )
        return re.sub(r"fonts/[\w.-]+\.(?:png|woff2)", lambda m: resource(m[0]), html)

    feed = template("feed")
    if not synthetic:
        feed = feed.replace("Synthetic X feed", "Recorded X posts")
    feed = feed.replace(
        "</body>",
        """<script>
    window.copilotReplay=parent.copilotReplay;const api=window.copilotReplay.api;
    </script><script>"""
        + (EXT / "panel.js").read_text()
        + "</script><script>"
        + (EXT / "feed.js").read_text()
        + "</script></body>",
    )
    html = template("index")
    policy = """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; img-src data:; media-src data:; frame-src 'self' about:; connect-src 'none'; form-action 'none'; base-uri 'none'">"""
    html = html.replace("<head>", "<head>" + policy)
    runtime = Path(__file__).with_name("runtime.js").read_text()
    license = (EXT / "fonts/LICENSE-Inter.txt").read_text()
    code_license = (ROOT / "LICENSE").read_text()
    return html.replace(
        "</body>",
        """<iframe id="timeline" title="Replay feed" style="border:0;position:fixed;inset:0;width:100%;height:100%;z-index:10;background:black"></iframe>
    <script>window.copilotReplay=("""
        + runtime
        + """)("""
        + encode(rows)
        + ","
        + encode(feed)
        + ","
        + encode(synthetic)
        + """);
    const api=window.copilotReplay.api;</script>
    <script>"""
        + (EXT / "archive.js").read_text()
        + """</script>
    <script type="text/plain" id="font-license">"""
        + license
        + """</script><script type="text/plain" id="code-license">"""
        + code_license
        + """</script></body>""",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("selection", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--media",
        type=Path,
        help="Reviewed PNGs or silent WebM/MP4 clips named by post ID",
    )
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(ROOT) or args.output.suffix != ".html":
        parser.error("Choose a new .html file outside the repository")
    with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        rows = collect(db, args.selection.read_text().split())
    if args.media:
        add_media(rows, args.media)
    with args.output.open("x") as out:
        out.write(bundle(rows))
    print(
        len(rows),
        "sources,",
        len({r["pitchId"] for r in rows}),
        "pitches,",
        sum("thumbnail" in r for r in rows),
        "cached portraits",
    )
