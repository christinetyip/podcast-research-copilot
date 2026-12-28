"""Recover literal programming language uses missed by extraction.

Index possible source spans separately from tool identities. A recovered span
cannot teach the archive a new name. Recheck only dependents of changed anchors.
"""

import json
import re

# These are usage constructions, not a list of supported languages.
NAME = r"([a-z][a-z0-9_]{1,34})(?![\w+-]|\.\w)"
ARTIFACT = (
    r"(?:browser|compiler|interpreter|renderer|emulator|kernel|server|client|"
    r"runtime|framework|library|database|driver|parser|editor|shell|cli|sdk|"
    r"app|application|plugin|engine|toolchain|debugger|bundler|transpiler)"
)
# "Built ... in" can express a place or elapsed time. Require a software
# artifact in the same clause, then resolve only against direct language evidence.
BUILD = re.compile(
    r"\b(?:built|building|build|wrote|writing|created|developed|implemented|rewrote|rebuilt)"
    r"\s+(?:[\w-]+,?\s+){0,5}?(?P<artifact>" + ARTIFACT + r")\s+"
    r"(?:from\s+scratch\s+)?(?:entirely\s+)?in\s+(?:pure\s+)?" + NAME,
    re.IGNORECASE,
)
PASSIVE = re.compile(
    r"\b(?P<artifact>" + ARTIFACT + r")\s+(?:(?:is|was)\s+)?"
    r"(?:built|written|implemented|coded|developed)\s+(?:from\s+scratch\s+)?"
    r"(?:entirely\s+)?in\s+(?:pure\s+)?" + NAME,
    re.IGNORECASE,
)
SLOTS = {
    "build": BUILD,
    "passive": PASSIVE,
    "trial": re.compile(
        r"\b(?:an? |the |my |our )" + NAME + r"\s+(?:poc|proof[- ]of[- ]concept)\b",
        re.IGNORECASE,
    ),
    "port": re.compile(
        r"\bport(?:ing|ed)? (?:[\w-]+ ){0,3}?(?:back )?to " + NAME, re.IGNORECASE
    ),
    "implementation": re.compile(
        r"\b(?:rewrit(?:e|ten|ing)|rewrote|rebu(?:ilt|ilding)|implemented|ported|coded)\b[^.!?\n]{0,48}?\bin (?:pure )?"
        + NAME,
        re.IGNORECASE,
    ),
    "use": re.compile(
        r"\b(?:written in |made in |in pure |built (?:\w+ )?with )" + NAME,
        re.IGNORECASE,
    ),
}
TECH = re.compile(
    r"\b(?:code|coding|programming|compiler|repo|repository|shell|cli|ported|builds?|bugs?|speedups?|benchmarks?|runtime|implementation|software|library|performance)\b",
    re.IGNORECASE,
)
UNRELATED = re.compile(
    r"\b(?:donors?|donat(?:e|ion)s?|medical|hospital|patients?|plasma|vampire\w*|gore|horror|tattoo|stain\w*|transfusion|glucose|specimen|dna|biomarker\w*)\b",
    re.IGNORECASE,
)
SPELLING = {
    v.casefold(): v
    for v in (
        "Rust",
        "Python",
        "Go",
        "Java",
        "JavaScript",
        "TypeScript",
        "Swift",
        "Kotlin",
        "Zig",
        "Ruby",
        "Scala",
        "Lua",
    )
}
BASELINE = re.compile(
    r"\b(?:from|against|than|over|versus|vs\.?)\s+(?:the |my |our )?"
    + NAME
    + r" (?:version|implementation|baseline)\b",
    re.IGNORECASE,
)


def install(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS language_spans(
            id TEXT REFERENCES posts(id) ON DELETE CASCADE,
            slug TEXT, surface TEXT, role TEXT, anchor INTEGER,
            PRIMARY KEY(id,slug));
        CREATE INDEX IF NOT EXISTS language_anchors ON language_spans(slug,anchor);
    """)


def spans(row):
    machine = json.loads(row["machine"])
    if not machine:
        return
    body = row["body"]
    if UNRELATED.search(body):
        return
    aliases = json.loads(row["manual"]).get("toolAliases", {})
    direct = {
        n.casefold() for n in [machine.get("product", ""), *machine.get("tools", [])]
    }
    tech = bool(TECH.search(body))
    seen = set()
    for role, pattern in SLOTS.items():
        for match in pattern.finditer(body):
            word = match[match.re.groups]
            slug = word.casefold()
            if slug in seen or slug in {
                "the",
                "new",
                "old",
                "our",
                "some",
                "this",
                "that",
                "their",
                "my",
                "an",
                "as",
                "from",
                "to",
                "back",
                "its",
                "another",
                "with",
                "for",
                "your",
            }:
                continue
            # A bare "written in ..." may be prose. Require a software cue
            # or an explicit paired workflow with a second named tool.
            if (
                role == "use"
                and not tech
                and not (
                    word[0].isupper()
                    and re.match(r"\s+(?:w/|with)\s+[A-Z]\w+", body[match.end() :])
                )
            ):
                continue
            seen.add(slug)
            # Only direct extraction (or a user pin) in implementation context
            # establishes a name. Never use derived links, titles or topic labels.
            named = (
                aliases[slug].casefold() == slug if slug in aliases else slug in direct
            )
            anchor = named and (
                role in ("implementation", "build", "passive")
                or (role == "port" and tech)
            )
            yield slug, word, role, int(anchor)


def anchors(db, ids):
    return {
        r[0]
        for pid in ids
        for r in db.execute(
            "SELECT slug FROM language_spans WHERE id=? AND anchor=1", (pid,)
        )
    }


def index(db, row):
    pid = row["id"]
    previous = set(
        map(
            tuple,
            db.execute(
                "SELECT slug,surface,role,anchor FROM language_spans WHERE id=?", (pid,)
            ),
        )
    )
    updated = set(spans(row))
    if updated == previous:
        return set()
    touched = {slug for slug, _, _, anchor in previous ^ updated if anchor}
    old = {slug: canonical(db, slug) for slug in touched}
    db.execute("DELETE FROM language_spans WHERE id=?", (pid,))
    db.executemany(
        "INSERT INTO language_spans VALUES(?,?,?,?,?)",
        ((pid, *span) for span in sorted(updated)),
    )
    return {slug for slug in touched if old[slug] != canonical(db, slug)}


def canonical(db, slug):
    row = db.execute(
        """SELECT surface FROM language_spans
        WHERE slug=? AND anchor=1
        ORDER BY surface=lower(surface),surface LIMIT 1""",
        (slug,),
    ).fetchone()
    return row[0] if row else None


def dependents(db, slugs):
    return {
        r[0]
        for slug in slugs
        for r in db.execute("SELECT id FROM language_spans WHERE slug=?", (slug,))
    }


def apply(db, p):
    """Keep the original span available to the corrections UI."""
    rows = db.execute(
        "SELECT * FROM language_spans WHERE id=? ORDER BY role='trial' DESC,slug",
        (p["id"],),
    )
    spellings = {}
    for row in rows:
        role, word = row["role"], row["surface"]
        build = None
        if role in ("build", "passive"):
            build = next(
                (
                    m
                    for m in SLOTS[role].finditer(p["body"])
                    if m[2].casefold() == row["slug"]
                ),
                None,
            )
        name = canonical(db, row["slug"])
        if not name:
            continue
        tools = p["tools"]
        baseline = BASELINE.search(p["body"]) if role == "trial" else None
        if role == "trial" and not TECH.search(p["body"]):
            continue
        # The POC is the subject; the previous implementation is the baseline.
        trial = (
            baseline
            and baseline[1].casefold() != row["slug"]
            and p["product"].casefold() in {"", row["slug"], baseline[1].casefold()}
        )
        broken = role == "port" and p["product"] and p["product"] not in tools
        generic = False
        if build:
            artifact = build["artifact"].casefold()
            generic_names = {artifact, "web " + artifact, "headless " + artifact}
            generic = p["product"].casefold() in generic_names
            tools[:] = [v for v in tools if v.casefold() not in generic_names]
        if trial or broken or generic or not p["product"]:
            p["product"] = word
            tools.insert(0, word)
        else:
            tools.append(word)
        spellings[row["slug"]] = name
        if trial and baseline[1].casefold() in SPELLING:
            spellings[baseline[1].casefold()] = SPELLING[baseline[1].casefold()]
            tools.insert(1, baseline[1])
    return spellings
