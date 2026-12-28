"""Local, reversible tool identities. Only direct observations vote on versions."""

import re
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import datetime, timezone

WINDOW = 7 * 86400
POLICY = 7
VERSION = r"\d+(?:\.\d+){0,3}"
GPT_SEPARATOR = r"(?:\s*[-‐‑–]\s*|\s+)"
GPT_NAME = re.compile(rf"GPT{GPT_SEPARATOR}({VERSION})(?:\s+([a-z]+))?", re.I)


def spelling(name):
    """Typography only. Require the explicit prefix and the exact version digits."""
    m = GPT_NAME.fullmatch(name)
    if not m:
        return name
    suffix = m[2] or ""
    if suffix and (suffix.islower() or suffix.isupper()):
        suffix = suffix.capitalize()
    return f"GPT-{m[1]}" + (f" {suffix}" if suffix else "")


def source_pattern(name):
    """Find an equivalent explicit span even if the extractor reformatted it."""
    m = GPT_NAME.fullmatch(name)
    if not m:
        return re.escape(name)
    return (
        r"GPT"
        + GPT_SEPARATOR
        + re.escape(m[1])
        + (r"\s+" + re.escape(m[2]) if m[2] else "")
    )


PREFIX = re.compile(rf"([a-z][\w-]*)[- ]v?({VERSION})\s+([a-z][\w-]*)", re.I)
SUFFIX = re.compile(rf"(.+?)[ -]v?({VERSION})", re.I)
RELEASE = re.compile(
    r"^(?:(?:today[, ]+)?we(?:'ve| are|'re)? (?:just )?(?:released|launched|shipped|releasing|launching|shipping)|announcing the release of)\s+",
    re.I,
)
CAUTION = re.compile(
    r"\b(?:yesterday|previous|old(?:er)?|legacy|last (?:year|week|month)|rumou?rs?|downgrad\w*|rollback|before the release|previously|ago|tomorrow|next (?:year|week|month))\b",
    re.I,
)
# A family name alone or a shared word like 'new' is insufficient.
DOMAINS = [
    re.compile(pattern, re.I)
    for pattern in (
        r"\b(?:pull requests?|(?:open(?:ing)?|mak(?:e|ing)|creat(?:e|ing)|submit(?:ting)?|merg(?:e|ing)|review(?:ing)?) (?:a |the |my |this )?PRs?|PR reviews?|LLMs?|models?|agents?|coding|code|codebase|IDE|parser|programming|debug\w*|repo|repositor(?:y|ies)|software|python|typescript|javascript|compiler|refactor\w*|unit tests?|inference|tokens?|prompts?|test suite|reasoning|benchmarks?)\b",
        r"\b(?:clips?|video|editing|render\w*|audio|podcasts?|footage|timeline|transcri\w*)\b",
        r"\b(?:databases?|queries|query|SQL|storage|migration|indexes|transactions?)\b",
        r"\b(?:design|prototyp\w*|typography|mockups?|components?|layouts?|wireframes?)\b",
    )
]


def parts(name):
    """Keep unknown formats distinct. Never silently collapse two model variants."""
    name = spelling(name.strip())
    m = PREFIX.fullmatch(name)
    if m and m[3].casefold() not in {
        "pro",
        "mini",
        "lite",
        "flash",
        "plus",
        "max",
        "ultra",
        "turbo",
    }:
        return m[3].casefold(), m[2]
    m = SUFFIX.fullmatch(name)
    if m and len(m[1]) >= 2:
        return m[1].casefold(), m[2]
    return name.casefold(), ""


def launch(body, name):
    """A first-party-style statement is a dated signal, not verified global availability."""
    text = body.strip()
    marker = RELEASE.match(text)
    if (
        not marker
        or CAUTION.search(text)
        or "?" in text
        or re.search(
            r"\b(?:not|never|might|could|beta|rumor|plan|soon|preview|future|will)\b",
            text,
            re.I,
        )
    ):
        return False
    tail = text[marker.end() :]
    return bool(
        re.match(
            source_pattern(name)
            + r"(?![\w-]|\.\d|\s+(?:mini|pro|plus|ultra|max|lite)\b)",
            tail,
            re.I,
        )
        and re.search(r"\b(today|now|just)\b", text, re.I)
    )


def domains(body, family):
    clean = re.sub(r"(?<!\w)" + re.escape(family) + r"(?!\w)", "", body, flags=re.I)
    return {i for i, pat in enumerate(DOMAINS) if pat.search(clean)}


def decide(item, evidence):
    """A decision is a derived browsing link. No inferred rows in evidence."""
    published = item["published"]
    body = item["body"]
    family = item["family"]
    if (
        item["pinned"]
        or CAUTION.search(body)
        or re.search(
            r"\b(?:unrelated|namesake|different (?:product|company|brand)|not (?:the |an? )?(?:AI |coding )?model|no relation|coming soon|will (?:launch|ship|be released)|unreleased)\b",
            body,
            re.I,
        )
        or re.search(
            r"(?<!\w)"
            + re.escape(family)
            + r"[ -]+(?:v?\d|pro\b|mini\b|lite\b|max\b|ultra\b|plus\b|flash\b|turbo\b)",
            body,
            re.I,
        )
        or re.search(r"\d\s+" + re.escape(family) + r"(?!\w)", body, re.I)
    ):
        return None
    # Never use a later burst as proof the version was in use at publication.
    prior, roots, simultaneous = set(), set(), set()
    before = defaultdict(set)
    votes = defaultdict(dict)
    names, launches = {}, {}
    future_launch = set()
    contexts = defaultdict(set)
    seen = set()
    for r in sorted(
        evidence,
        key=lambda x: (x["published"] > published, abs(x["published"] - published)),
    ):
        delta = r["published"] - published
        if r["id"] == item["id"] or abs(delta) > WINDOW:
            continue
        version = r["direct"].casefold()
        author = r["handle"].casefold()
        if delta == 0:
            simultaneous.add(version)
            continue
        if delta < 0:
            if author == item["handle"].casefold():
                prior.add(version)
            if r["id"] == item["parent"]:
                roots.add(version)
        if not r["pinned"] and (
            r["kind"] in {"repeat", "prediction"}
            or re.search(
                r"\b(?:rumou?r\w*|leak\w*|upcoming|unreleased|will launch|will ship|next month|coming soon)\b",
                r["body"],
                re.I,
            )
        ):
            continue
        if r["launch"]:
            if delta < 0:
                launches.setdefault(version, r)
            else:
                future_launch.add(version)
        duplicate = (version, " ".join(r["body"].casefold().split()))
        if duplicate in seen:
            continue
        seen.add(duplicate)
        if delta < 0:
            before[version].add(author)
        # One vote per author and version. Distance halves its weight every
        # two days. Later corroboration has half the weight of earlier use.
        weight = 2 ** (-abs(delta) / (48 * 3600)) * (0.5 if delta > 0 else 1)
        if r["kind"] == "correction":
            weight *= 1.25
        votes[version][author] = max(weight, votes[version].get(author, 0))
        contexts[version].update(domains(r["body"], family))
        names[version] = r["direct"]
    if not before:
        return None
    # A successor first seen after publication does not displace a prior release.
    scores = {v: sum(votes[v].values()) for v in before}
    top = max(scores, key=scores.get)
    n = len(votes[top])
    share = scores[top] / sum(scores.values())
    if (
        share < 0.8
        or (prior | roots | simultaneous) - {top}
        or (top in future_launch and top not in launches)
    ):
        return None
    if n < (2 if prior or roots else 3):
        return None
    if re.search(
        r"\b(?:camera|car|fashion|toy|clothing|scale|railway|vehicle|catwalk)\b[^.!?]{0,40}\bmodels?\b|\b(?:automobile|dealership|bakery|coffee|runway|airline|flew (?:on|with)|flight to)\b",
        body,
        re.I,
    ):
        return None
    # "Model" can describe a person or a physical product. Require an
    # additional application cue in the shorthand post itself.
    usage = re.sub(r"\bmodels?\b", "", body, flags=re.I)
    if not domains(usage, family).intersection(contexts[top]):
        return None
    earlier = len(before[top])
    reason = (
        f"{n} authors named this version or had a local confirmation within 7 days either side of this post. "
        f"{earlier} of those authors had earlier evidence. This version has {share:.0%} of the weighted support among versions already mentioned. "
        "Closer posts weigh more. The usage context fits."
    )
    if prior:
        reason += " This author also named it."
    if roots:
        reason += " The linked parent named it."
    release = launches.get(top)
    if release:
        stamp = datetime.fromtimestamp(release["published"], timezone.utc).strftime(
            "%d %b %Y %H:%M UTC"
        )
        reason += f" A post by @{release['handle']} on {stamp} looks like a release announcement."
    return names[top], reason, release["id"] if release else ""


def install(db):
    existing = db.execute(
        "SELECT 1 FROM sqlite_master WHERE name='tool_identity'"
    ).fetchone()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS tool_identity(
          id TEXT REFERENCES posts(id) ON DELETE CASCADE,
          direct TEXT, family TEXT, version TEXT, pinned INTEGER, launch INTEGER,
          name TEXT, slug TEXT, certainty TEXT, why TEXT, release_id TEXT,
          PRIMARY KEY(id,direct));
        CREATE INDEX IF NOT EXISTS family_versions ON tool_identity(family,version);
        CREATE INDEX IF NOT EXISTS tool_match ON tool_identity(slug,id);
        CREATE TABLE IF NOT EXISTS reply_parent(
          id TEXT PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE, parent TEXT);
        CREATE VIEW IF NOT EXISTS tool_matches AS
          SELECT id,slug,min(name) name,min(CASE certainty WHEN 'explicit' THEN 0
            WHEN 'confirmed' THEN 1 ELSE 2 END) level
          FROM tool_identity GROUP BY id,slug;
    """)
    return not existing or db.execute("PRAGMA user_version").fetchone()[0] < POLICY


def families(db, ids):
    return {
        r[0]
        for pid in ids
        for r in db.execute("SELECT family FROM tool_identity WHERE id=?", (pid,))
    }


def project(db, p, refresh=True):
    pid = p["id"]
    old = {
        r[0]
        for r in db.execute(
            "SELECT family FROM tool_identity WHERE id=? AND version<>''", (pid,)
        )
    }
    bare = set()
    db.execute("DELETE FROM tool_identity WHERE id=?", (pid,))
    if p["status"] == "ready" or p["origin"] != "source":
        aliases = p.get("toolAliases", {})
        for name in p["tools"]:
            family, version = parts(name)
            (old if version else bare).add(family)
            pinned = name in aliases.values()
            confirmed = pinned and not any(k == name.casefold() for k in aliases)
            status = "confirmed" if confirmed else "explicit"
            # Only literal version names can anchor an announcement.
            announced = bool(version and not confirmed and launch(p["body"], name))
            db.execute(
                "INSERT OR IGNORE INTO tool_identity VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    pid,
                    name,
                    family,
                    version,
                    int(pinned),
                    int(announced),
                    name,
                    name.casefold(),
                    status,
                    "",
                    "",
                ),
            )
    if refresh:
        reassess(db, old)
        # A new unversioned observation cannot affect other posts.
        reassess(db, bare - old, only=pid)


def reassess(db, groups, only=None):
    for family in groups:
        # Keep the source name and inferred group separate even after many passes.
        rows = db.execute(
            """SELECT i.*,p.published,p.body,p.handle, r.parent,
                        json_extract(p.machine,'$.kind') kind
                       FROM tool_identity i JOIN posts p USING(id)
                       LEFT JOIN reply_parent r USING(id)
                       WHERE i.family=? AND (? IS NULL OR i.id=? OR i.version<>'')
                       ORDER BY p.published,p.id""",
            (family, only, only),
        ).fetchall()
        # A reviewed version spelling can transfer. A family nickname never
        # becomes a global alias, even after a manual correction.
        aliases = defaultdict(set)
        for src, dst in db.execute(
            """
            SELECT a.key,a.value FROM tool_identity i JOIN posts p USING(id),
              json_each(p.manual,'$.toolAliases') a
            WHERE i.family=? AND i.pinned AND a.value=i.direct
        """,
            (family,),
        ):
            if (
                src.casefold() != dst.casefold()
                and parts(src) == parts(dst)
                and parts(src)[1]
            ):
                aliases[spelling(src).casefold()].add(dst)
        anchors = []
        for r in rows:
            if not r["version"]:
                continue
            choices = aliases[r["direct"].casefold()]
            name = (
                next(iter(choices))
                if not r["pinned"] and len(choices) == 1
                else r["direct"]
            )
            if name != r["name"]:
                shared = name != r["direct"]
                db.execute(
                    """UPDATE tool_identity SET name=?,slug=?,certainty=?,why=?
                              WHERE id=? AND direct=?""",
                    (
                        name,
                        name.casefold(),
                        "confirmed" if shared else "explicit",
                        "Same version, using a name you confirmed." if shared else "",
                        r["id"],
                        r["direct"],
                    ),
                )
            anchors.append(dict(r, direct=name))
        stamps = [a["published"] for a in anchors]
        for r in rows:
            if r["pinned"] or r["version"]:
                continue
            start = bisect_left(stamps, r["published"] - WINDOW)
            end = bisect_right(stamps, r["published"] + WINDOW)
            match = decide(r, anchors[start:end]) if end > start else None
            name, why, release = match or (r["direct"], "", "")
            if (name, why, release) != (r["name"], r["why"], r["release_id"]):
                db.execute(
                    """UPDATE tool_identity SET name=?,slug=?,certainty=?,why=?,release_id=?
                           WHERE id=? AND direct=?""",
                    (
                        name,
                        name.casefold(),
                        "likely" if match else "explicit",
                        why,
                        release,
                        r["id"],
                        r["direct"],
                    ),
                )


def details(db, pid):
    return [
        dict(r)
        for r in db.execute(
            """SELECT direct, name, certainty, why, release_id
      FROM tool_identity WHERE id=? AND certainty!='explicit'""",
            (pid,),
        )
    ]


def related_tools(db, name, now, hours=48, exclude_author=""):
    """Other groups in this family are leads only. Never count them as matches."""
    family, version = parts(name)
    if not family:
        return []
    start = now - 3600 * float(hours) if hours else 0
    return [
        dict(r)
        for r in db.execute(
            """
        SELECT min(t.name) name,count(DISTINCT t.id) count,
        count(DISTINCT lower(p.handle)) authors, t.slug=? unresolved
        FROM tool_identity t JOIN posts p USING(id)
        WHERE t.family=? AND t.slug<>? AND (t.slug=? OR ?)
          AND p.published BETWEEN ? AND ? AND lower(p.handle)<>?
          AND NOT EXISTS (SELECT 1 FROM tool_identity i WHERE i.id=t.id AND i.slug=?)
        GROUP BY t.slug ORDER BY count DESC,t.slug LIMIT 5""",
            (
                family,
                family,
                name.casefold(),
                family,
                int(not version),
                start,
                now,
                exclude_author.casefold(),
                name.casefold(),
            ),
        )
    ]
