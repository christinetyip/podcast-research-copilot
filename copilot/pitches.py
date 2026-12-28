"""Transactional podcast projections. No language model runs on a read."""

import hashlib
import json
import re
from difflib import SequenceMatcher

CATEGORIES = (
    "Intent",
    "Intelligence",
    "Verification",
    "Speed",
    "Local AI",
    "Orchestration",
)
ACTIONS = ("creates", "strengthens", "challenges", "background", "irrelevant")
WEIGHT = {
    "correction": 6,
    "firsthand": 5,
    "creator": 4,
    "criticism": 4,
    "other": 2,
    "repeat": 0,
}
STOP = set(
    "is if who this there a that can of on how it the do for we and could should you by these to an in more what will does was or are with my but have has why when than from using used use your our would be as at they i so some their which out did about into get better new".split()
)


def words(text):
    return {
        re.sub(r"(?<=....)s$", "", x)
        for token in re.findall(r"[a-z0-9][a-z0-9.+#_-]+", text.lower())
        if (x := token.rstrip("."))
        if x not in STOP
    }


def same(a, b):
    x, y = words(a), words(b)
    if a.casefold() == b.casefold():
        return True
    if not x or not y:
        return False
    return (len(x & y) >= 3 and len(x & y) / len(x | y) >= 0.8) or SequenceMatcher(
        None, a.lower(), b.lower()
    ).ratio() > 0.94


def install(db):
    db.executescript("""
      CREATE TABLE IF NOT EXISTS pitch(id TEXT PRIMARY KEY, title TEXT DEFAULT '', filter TEXT DEFAULT '',
       dismissed INTEGER DEFAULT 0, pos INTEGER, notes TEXT DEFAULT '', opener TEXT DEFAULT '', ack TEXT DEFAULT '', rev INTEGER DEFAULT 0);
      CREATE TABLE IF NOT EXISTS contribution(
       id TEXT PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE,
       pitch TEXT NOT NULL REFERENCES pitch(id), decision TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS pitch_sources ON contribution(pitch);
      CREATE TRIGGER IF NOT EXISTS removed_contribution AFTER DELETE ON contribution
        BEGIN UPDATE pitch SET rev=rev+1 WHERE id=old.pitch; END;
      CREATE TRIGGER IF NOT EXISTS edited_source AFTER UPDATE OF manual ON posts
        WHEN old.manual<>new.manual BEGIN
         UPDATE pitch SET rev=rev+1 WHERE id=(SELECT pitch FROM contribution WHERE id=new.id);
        END;
    """)


def check(data, origin):
    """Shape already grounded by editorial.validate for live input. No legacy fields required."""
    a = data.get("action")
    if a not in ACTIONS:
        raise ValueError("Invalid editorial decision")
    d = {
        k: str(data.get(k) or "").strip()[:800]
        for k in (
            "category",
            "secondary",
            "target",
            "question",
            "addition",
            "evidence",
            "experiment",
            "challenge",
            "kind",
        )
    }
    if d["category"] and d["category"] not in CATEGORIES:
        raise ValueError("Invalid filter")
    if d["secondary"] not in CATEGORIES or d["secondary"] == d["category"]:
        d["secondary"] = ""
    if a in ACTIONS[:3] and not (d["evidence"] and d["addition"] and d["category"]):
        raise ValueError("Need evidence and a reason")
    if a == "creates" and not d["question"].endswith("?"):
        raise ValueError("Need a question")
    if a in ("strengthens", "challenges") and not d["target"]:
        raise ValueError("Missing idea")
    if a == "challenges" and not d["challenge"]:
        raise ValueError("Missing claim")
    if a == "irrelevant":
        d = {k: "" for k in d}
    tools = data.get("tools", [])[:6]
    episode = data.get("episode") if a != "irrelevant" else None
    if episode and not re.fullmatch(
        r"https://(?:www\.)?(?:superlinear\.fm|youtu\.be|youtube\.com)/[^\s]+",
        episode.get("url", ""),
    ):
        raise ValueError("Unverified episode link")
    return dict(
        d,
        action=a,
        episode=episode,
        origin=origin,
        tools=tools,
        product=next(iter(tools), ""),
        title=d["question"],
        finding=d["evidence"],
        take=d["addition"],
        caveat=d["challenge"],
    )


def binding(db, pid):
    return db.execute(
        "SELECT pitch,decision FROM contribution WHERE id=?", (pid,)
    ).fetchone()


def candidates(db, body, exclude=""):
    """Read-only shortlist. No provisional embeddings, data or prompts cached."""
    query = words(body)
    groups = {}
    for row in db.execute(
        """SELECT p.id,p.title,m.machine,c.decision FROM pitch p JOIN contribution c ON c.pitch=p.id JOIN posts m ON m.id=c.id
         WHERE c.id<>? AND c.decision<>'background' ORDER BY m.published""",
        (exclude,),
    ):
        r = json.loads(row["machine"])
        if not r.get("action"):
            continue
        obj = groups.setdefault(
            row["id"],
            dict(
                id=row["id"],
                question=row["title"] or r.get("question", ""),
                category=r["category"],
                examples=[],
                tools=[],
            ),
        )
        if row["decision"] == "creates" and not row["title"]:
            obj["question"] = r["question"]
        obj["examples"].append(r["evidence"][:180])
        obj["tools"] = list(dict.fromkeys(obj["tools"] + r["tools"]))[:8]
    matches = []
    for o in groups.values():
        topic = words(o["question"])
        o["examples"].sort(key=lambda s: len(words(s) & query), reverse=True)
        o["examples"] = o["examples"][:2]
        overlap = query & words(" ".join([o["question"], *o["examples"], *o["tools"]]))
        if len(overlap) >= 2 or (overlap & topic and len(max(overlap, key=len)) >= 6):
            matches.append((len(overlap) + len(topic & query), o))
    return [o for _, o in sorted(matches, key=lambda t: -t[0])[:4]]


def evidence_kind(kind, body):
    """Treat the model's first-person attribution as a hypothesis."""
    if kind != "firsthand":
        return kind
    speaker = r"\b(?:I|we|my|our)\b"
    report = r"\b(?:test(?:ed|ing|s)?|tri(?:ed|al)|ran|reran|found|measured|built|made|shipped|switched|let|used|port(?:ed)?|wrote|saw|fixed|caught|improved|replaced|cut|saved|failed|broke|compared|benchmarked|asked|added|reduced|implemented|indexed|experiment(?:ed)?|started|changed|recorded|lost|got)\b"
    return (
        "firsthand"
        if re.search(speaker + r"[^.!?\n]{0,100}?" + report, body, re.I)
        else "other"
    )


def correct_returning_author(db, pid, m, body):
    """An explicit correction can point back to a test even without matching its question."""
    if m["origin"] != "live" or m["kind"] != "correction" or m["action"] != "creates":
        return
    if not re.match(r"^(?:correction|retract(?:ion|ing))\b", body, re.I):
        return
    rows = db.execute(
        """SELECT c.pitch,p.machine FROM posts p JOIN contribution c USING(id) JOIN posts n ON n.id=?
       WHERE p.handle=n.handle COLLATE NOCASE AND p.id<>n.id AND p.published<=n.published
       AND c.decision!='background' ORDER BY p.published DESC""",
        (pid,),
    )
    matches = {}
    for group, raw in rows:
        prior = json.loads(raw)
        overlap = words(prior["evidence"]) & words(body)
        # A generic phrase mislabelled as a tool must not hide a matching claim.
        proper = [
            name
            for name in prior.get("tools", []) + m["tools"]
            if any(c.isupper() for c in name)
        ]
        overlap -= words(" ".join(proper)) | words(
            "agent coding test model ran run reran same current original"
        )
        if len(overlap) >= 3 and sum(len(word) >= 6 for word in overlap) >= 2:
            matches.setdefault(group, prior)
    if len(matches) != 1:
        return
    group, prior = next(iter(matches.items()))
    # Do not publish a generated comparison from a proposal that missed the link.
    m.update(
        target=group,
        action="challenges",
        challenge=prior["evidence"][:180],
        caveat="",
        category=prior["category"],
        question=prior["question"],
        title=prior["question"],
        experiment="",
        addition="The author revised the earlier report. Check the corrected result before using it on air.",
    )
    m["take"] = m["addition"]


def attach(db, pid, m, body):
    a = m["action"]
    if m["evidence"] and " ".join(m["evidence"].split()) not in " ".join(body.split()):
        raise ValueError("Unverified evidence")
    old = binding(db, pid)
    dest = m["target"]

    def valid(i):
        return db.execute(
            "SELECT 1 FROM contribution WHERE pitch=? AND decision<>'background' LIMIT 1",
            (i,),
        ).fetchone()

    if a == "creates":
        dest = None
        for row in db.execute(
            "SELECT c.pitch,p.machine FROM contribution c JOIN posts p USING(id) WHERE c.decision!='background'"
        ):
            data = json.loads(row["machine"])
            if data.get("category") == m["category"] and same(
                data.get("question", ""), m["question"]
            ):
                dest = row["pitch"]
                break
        if not dest and old and old["decision"] != "background":
            dest = old["pitch"]
        if not dest:
            dest = pid
            # Repeated use of a deleted ID cannot attach to unrelated remaining sources.
            if valid(dest):
                dest = str(
                    int(
                        hashlib.sha256((pid + m["question"]).encode()).hexdigest()[:15],
                        16,
                    )
                )
            db.execute("INSERT OR IGNORE INTO pitch(id) VALUES(?)", (dest,))
        elif not old or old["pitch"] != dest:
            a = "strengthens"
    elif a == "irrelevant" or not dest:
        dest = None
    elif not valid(dest):
        raise ValueError("The cited idea is no longer available")
    if a == "challenges" and m["origin"] == "live":
        if not any(
            json.loads(r[0]).get("evidence", "").startswith(m["challenge"])
            for r in db.execute(
                "SELECT machine FROM posts JOIN contribution USING(id) WHERE pitch=? AND id<>? AND decision!='background'",
                (dest, pid),
            )
        ):
            raise ValueError("Challenged evidence changed")
    if old:
        db.execute("DELETE FROM contribution WHERE id=?", (pid,))
    if dest:
        for row in db.execute(
            "SELECT body,machine FROM posts JOIN contribution USING(id) WHERE pitch=?",
            (dest,),
        ):
            if (
                same(row["body"], body)
                or m["evidence"]
                and m["evidence"] == json.loads(row["machine"]).get("evidence")
            ):
                a = "background"
                break
        db.execute("INSERT INTO contribution VALUES(?,?,?)", (pid, dest, a))
        db.execute("UPDATE pitch SET rev=rev+1 WHERE id=?", (dest,))


def drop_orphan_claims(store):
    """A challenge may quote an earlier post. Invalidate this copy on removal."""
    db = store.db
    for (
        pid,
        group,
        raw,
    ) in db.execute("""SELECT id,pitch,machine FROM posts JOIN contribution USING(id)
            WHERE decision='challenges'""").fetchall():
        data = json.loads(raw)
        if data.get("origin") != "live" or not data.get("challenge"):
            continue
        if any(
            json.loads(r[0]).get("evidence", "").startswith(data["challenge"])
            for r in db.execute(
                "SELECT machine FROM posts JOIN contribution USING(id) WHERE pitch=? AND id<>? AND decision!='background'",
                (group, pid),
            )
        ):
            continue
        data.update(action="strengthens", challenge="", caveat="")
        db.execute(
            "UPDATE posts SET machine=?,vector=NULL WHERE id=?", (json.dumps(data), pid)
        )
        db.execute("UPDATE contribution SET decision='strengthens' WHERE id=?", (pid,))
        db.execute("UPDATE pitch SET rev=rev+1 WHERE id=?", (group,))
        store._project(pid)


def digest(posts):
    items = [
        (
            p["id"],
            p["editorial"]["action"],
            p["finding"],
            p["caveat"],
            p["editorial"]["addition"],
        )
        for p in posts
        if p["editorial"]["action"] != "background"
    ]
    return hashlib.sha256(json.dumps(items).encode()).hexdigest()


def pitch(store, i, detail=False, panel=False):
    db = store.db
    row = db.execute("SELECT * FROM pitch WHERE id=?", (i,)).fetchone()
    if not row:
        return None
    posts = [
        store._post(r, private=detail)
        for r in db.execute(
            "SELECT p.* FROM posts p JOIN contribution c USING(id) WHERE c.pitch=? ORDER BY published DESC,p.id DESC",
            (i,),
        )
    ]

    def ed(p):
        return p["editorial"]

    core = [p for p in posts if ed(p)["action"] != "background"]
    if not core and (row["pos"] is None or panel):
        return None
    lead = next(
        (p for p in core if ed(p)["action"] == "creates"), next(iter(core), None)
    )
    current = ed(core[0]) if core else {}
    base = ed(lead) if lead else {}
    question = row["title"] or base.get("question") or "What should we test next?"
    if panel and row["dismissed"]:
        return None
    people = {}
    for p in sorted(
        posts,
        key=lambda p: (
            ed(p)["action"] == "background",
            -WEIGHT.get(p["kind"], 1),
            -p["published"],
        ),
    ):
        people.setdefault(
            p["handle"].casefold(),
            {
                k: p[k]
                for k in (
                    "id",
                    "author",
                    "handle",
                    "published",
                    "kind",
                    "finding",
                    *(["body"] if panel else []),
                )
            },
        )
    result = dict(
        id=i,
        rev=row["rev"],
        question=question,
        category=row["filter"] or base.get("category", ""),
        secondary=base.get("secondary", ""),
        addition=current.get("addition", ""),
        experiment=current.get("experiment") or base.get("experiment", ""),
        episode=next((ed(p)["episode"] for p in core if ed(p).get("episode")), None),
        contributors=list(people.values())[:6],
        authors=len(people),
        count=len(posts),
        updated=core[0]["published"] if core else 0,
        tools=list(dict.fromkeys(t for p in core for t in p["tools"]))[:6],
        dismissed=bool(row["dismissed"]),
    )
    if panel:
        return result
    result["outline"] = (
        None
        if row["pos"] is None
        else dict(
            position=row["pos"],
            text=row["notes"],
            question=row["opener"],
            changed=digest(posts) != row["ack"],
        )
    )
    if detail:
        result["posts"] = posts
    rated = [WEIGHT.get(p["kind"], 1) for p in core]
    result["score"] = (
        max(rated, default=0)
        + int(bool(result["experiment"])) * 3
        + 3 * int(any(ed(p)["action"] == "challenges" for p in core))
        + min(3, len({p["handle"].lower() for p in core if p["kind"] != "repeat"}))
    )
    # Favor a concrete test and a reason to revisit prior coverage. Cap the
    # contribution of repeated attention. Publication date breaks ties.
    concrete = any(
        re.search(r"\b\d+(?:[.\d]*)(?:%|x|×|ms|s|GB)?\b", p["finding"])
        for p in core
        if p["kind"] == "firsthand"
    )
    result["score"] += int(concrete) + int(
        bool(result["episode"] and result["experiment"])
    )
    result["readyForReview"] = bool(
        any(ed(p)["action"] == "challenges" for p in core)
        or (len({p["handle"].casefold() for p in core}) > 1 and result["experiment"])
        or (concrete and result["experiment"])
    )
    return result


def overview(store):
    rows = [pitch(store, r[0]) for r in store.db.execute("SELECT id FROM pitch")]
    return sorted(
        filter(None, rows),
        key=lambda p: (not p["readyForReview"], -p["score"], -p["updated"], p["id"]),
    )


def edit(store, req):
    db = store.db
    i = req["id"]
    op = req["op"]
    item = pitch(store, i, True)
    if not item or item["rev"] != req.get("rev"):
        raise ValueError("Idea changed. Refresh and try again.")
    if op in ("restore", "dismiss"):
        db.execute("UPDATE pitch SET dismissed=? WHERE id=?", (op == "dismiss", i))
    elif op == "edit":
        q = req.get("question", item["question"]).strip()
        c = req.get("category", item["category"])
        if c not in CATEGORIES or not q or len(q) > 240:
            raise ValueError("Check question and category")
        db.execute("UPDATE pitch SET title=?,filter=? WHERE id=?", (q, c, i))
    elif op == "merge":
        target = req["target"]
        other = pitch(store, target)
        if not other or other["dismissed"] or target == i:
            raise ValueError("Choose another active idea")
        if item["outline"] and other["outline"]:
            raise ValueError("Remove one segment from the outline first")
        if item["outline"]:
            db.execute(
                "UPDATE pitch SET (pos,notes,opener)=(SELECT pos,notes,opener FROM pitch WHERE id=?) WHERE id=?",
                (i, target),
            )
        db.execute("UPDATE pitch SET pos=NULL,dismissed=1 WHERE id=?", (i,))
        db.execute(
            "UPDATE contribution SET pitch=?,decision=CASE WHEN decision='creates' THEN 'strengthens' ELSE decision END WHERE pitch=?",
            (target, i),
        )
        db.execute("UPDATE pitch SET rev=rev+1 WHERE id=?", (target,))
    elif op == "add" and not item["outline"]:
        db.execute(
            "UPDATE pitch SET pos=(SELECT coalesce(max(pos),0)+1 FROM pitch),ack=?,dismissed=0 WHERE id=?",
            (digest(item["posts"]), i),
        )
    elif not item["outline"]:
        raise ValueError("Add this idea first")
    elif op == "remove":
        db.execute("UPDATE pitch SET pos=NULL WHERE id=?", (i,))
    elif op in ("up", "down"):
        pos = item["outline"]["position"]
        order = "> ? ORDER BY pos ASC" if op == "down" else "< ? ORDER BY pos DESC"
        neighbor = db.execute(
            "SELECT id,pos FROM pitch WHERE pos " + order + " LIMIT 1", (pos,)
        ).fetchone()
        if neighbor:
            db.execute(
                "UPDATE pitch SET pos=?,rev=rev+1 WHERE id=?", (pos, neighbor[0])
            )
            db.execute("UPDATE pitch SET pos=? WHERE id=?", (neighbor[1], i))
    elif op in ("notes", "segment"):
        value = req.get("text" if op == "notes" else "question", "").strip()
        if len(value) > (5000 if op == "notes" else 240):
            raise ValueError("Edit too long")
        db.execute(
            "UPDATE pitch SET "
            + ("notes" if op == "notes" else "opener")
            + "=? WHERE id=?",
            (value, i),
        )
    elif op == "ack":
        db.execute("UPDATE pitch SET ack=? WHERE id=?", (digest(item["posts"]), i))
    else:
        raise ValueError("Unknown edit")
    db.execute("UPDATE pitch SET rev=rev+1 WHERE id=?", (i,))
    store._tick()
    return True
