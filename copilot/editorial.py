"""One bounded proposal. Resolve evidence and references against local data only."""

import re

from copilot.catalogue import match, terms
from copilot.inference import STRING, complete, evidence_text
from copilot.pitches import ACTIONS, CATEGORIES, WEIGHT
from copilot.taxonomy import workflow_tools

PROMPT = """You are a podcast editor. Find a useful debate for builders using coding agents, based only on the numbered NEW source. Existing pitches are optional matches, not facts about NEW.
1. Copy all named software, language and model names in NEW as tools. No invented versions.
2. Choose creates for a concrete building technique, test result or tradeoff. Ask a NEW testable decision starting Can, Should or When should. Never ask a trivia question answered by the post. Choose irrelevant for unrelated material. Choose background for hearsay, routine announcements and repeated claims.
3. When NEW directly addresses an existing question: strengths or additional results = strengthens, corrections or comparable counterexamples = challenges. Select its number as target. Different tasks using one tool do not qualify. Never conflate baselines.
4. category: Intent (specs or interactive controls), Intelligence (context), Verification (checking, reviews), Speed (performance), Local AI (hardware), Orchestration (delegating or resuming). kind firsthand if author ran the test. line = best supporting NEW sentence.
5. addition: the consequence of this specific result for builders, not a generic caveat. experiment: one controlled comparison we could try. Max 16 words per field. No invented numbers. Leave unused strings empty."""


def relevant_words(text):
    return terms(text) - set(
        "but for use our still team only like their found had him have has his than new first second another got tried ten did ran caught missed".split()
    )


def alignment(body, p):
    # Never consolidate based solely on a shared product or the existence of tests.
    common = relevant_words(body) - terms(" ".join(p.get("tools", [])))
    stem = common & relevant_words(p["question"])
    detail = common & relevant_words(" ".join(p["examples"]))
    return len(stem) + len(stem | detail)


def obvious_match(body, candidates):
    scored = sorted(((alignment(body, p), p) for p in candidates), key=lambda x: -x[0])
    if (
        scored
        and scored[0][0] >= 5
        and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 2)
    ):
        return scored[0][1]
    return None


class EchoedSuggestion(ValueError):
    """A suggested question was copied into a supposedly new proposal."""


def validate(result, body, candidates):
    required = {
        "action",
        "target",
        "category",
        "secondary",
        "question",
        "addition",
        "evidence",
        "kind",
        "tools",
        "experiment",
        "challenge",
        "episode",
    }
    if set(result) != required or not all(
        isinstance(result[k], str) for k in required - {"tools", "episode"}
    ):
        raise ValueError("Invalid proposal")
    if (
        not isinstance(result["tools"], list)
        or len(result["tools"]) > 6
        or any(
            not isinstance(t, str) or not t or t not in body for t in result["tools"]
        )
    ):
        raise ValueError("Ungrounded tool")
    action = result["action"]
    if action not in ACTIONS or result["kind"] not in WEIGHT:
        raise ValueError("Invalid decision")
    if any(
        v and v not in CATEGORIES for v in (result["category"], result["secondary"])
    ):
        raise ValueError("Unknown editorial filter")
    if result["secondary"] and result["secondary"] == result["category"]:
        raise ValueError("Duplicate filter")
    target = next((x for x in candidates if x["id"] == result["target"]), None)
    if (
        (result["target"] and not target)
        or (action in ("strengthens", "challenges") and not target)
        or (target and action in ("creates", "irrelevant"))
    ):
        raise ValueError("Unexpected target")
    quote = result["evidence"]
    if quote and quote not in body:
        raise ValueError("Unsupported excerpt")
    if result["episode"] and result["episode"] != match(body):
        raise ValueError("Unsupported episode")
    if action == "irrelevant" and any(
        result[k]
        for k in (
            "category",
            "secondary",
            "question",
            "addition",
            "episode",
            "evidence",
            "experiment",
            "challenge",
        )
    ):
        raise ValueError("Unrelated post has angle")
    if action == "background" and (result["question"] or result["experiment"]):
        raise ValueError("Context cannot start a pitch")
    if action in ACTIONS[:3]:
        q = result["question"]
        if not (
            result["category"]
            and len(quote) >= 5
            and 10 <= len(result["addition"]) <= 270
            and 10 <= len(q) <= 155
            and q.endswith("?")
        ):
            raise ValueError("Incomplete angle")
        if result["kind"] == "repeat":
            raise ValueError("Repeat is background")
        if action == "creates" and any(
            q.casefold() == c["question"].casefold() for c in candidates
        ):
            raise EchoedSuggestion("Echoed suggestion")
        if target and q != target["question"]:
            raise ValueError("Unexpected question")
        if result["addition"].casefold() in {
            c["question"].casefold() for c in candidates
        }:
            raise ValueError("Echoed question")
        text = result["addition"] + " " + ("" if target else q)
        if re.search(
            r"https?://|\bEP\s*\d+|\bSuperlinear\b|\bWE (?:ALREADY|NEVER) (?:DISCUSSED|COVERED)",
            text + " " + result["experiment"],
            re.I,
        ):
            raise ValueError("Outside reference")
        for n in re.findall(r"(?<!\w)\d+(?:\.\d+)?%?", text):
            if not re.search(r"(?<!\d)" + re.escape(n) + r"(?!\d)", body):
                raise ValueError("Unverified number")
    if action == "challenges":
        if not result["challenge"] or result["challenge"] not in target["examples"]:
            raise ValueError("No cited claim")
    elif result["challenge"]:
        raise ValueError("Unexpected challenge")
    return result


def extract(client, body, candidates):
    lines = [
        x.strip()[:500]
        for x in re.split(r"(?<=[.!?])\s+|\n+", body[:5000])
        if x.strip() and evidence_text(x.strip())
    ][:24]
    if not lines:
        raise ValueError("No usable evidence")
    options = {str(i): p for i, p in enumerate(candidates[:4], 1) if alignment(body, p)}

    def enum(values):
        return dict(type="string", enum=list(values))

    fields = dict(
        tools={"type": "array", "maxItems": 6, "items": STRING},
        action=enum(ACTIONS if options else ("creates", "background", "irrelevant")),
        question=STRING,
        kind=enum(WEIGHT),
        target=enum(["", *options]),
        category=enum(["", *CATEGORIES]),
        line={"type": "integer", "minimum": 1, "maximum": len(lines)},
        addition=STRING,
        experiment=STRING,
    )
    data = dict(
        existing={
            i: dict(question=p["question"], example=next(iter(p["examples"]), ""))
            for i, p in options.items()
        },
        NEW=dict(enumerate(lines, 1)),
    )
    episode = match(body)
    if episode:
        data["prior_discussion"] = episode["passage"]
        data["direction"] = (
            "Ask what NEW lets us test beyond that practice. No episode names, numbers or claims in the answer."
        )
    raw = complete(client, PROMPT, data, fields, 208)
    if (
        not isinstance(raw, dict)
        or set(raw) != set(fields)
        or not all(
            isinstance(raw[k], str) for k in fields if k not in ("tools", "line")
        )
        or not isinstance(raw["tools"], list)
        or not all(isinstance(t, str) for t in raw["tools"])
    ):
        raise ValueError("Bad reply")
    if (
        any(raw[k] not in f["enum"] for k, f in fields.items() if "enum" in f)
        or type(raw["line"]) is not int
        or not 1 <= raw["line"] <= len(lines)
    ):
        raise ValueError("Bad choice")
    for k in ("question", "addition", "experiment"):
        raw[k] = re.sub(r"</think>.*$", "", raw[k], flags=re.S).strip()
        if re.search(r"[<>{}]", raw[k]):
            raise ValueError("Malformed text")
    proposed = [t for t in raw["tools"] if not re.search(r"['’]s\s", t)]
    _, tools = workflow_tools("", proposed, " ".join(lines))
    a = raw["action"]
    if (
        a == "background"
        and not raw["target"]
        and not tools
        and not re.search(
            r"\b(?:agents?|models?|llm|inference|coding|tokens?|prompt|programming|developer|applications?|software|compile|compiler|compute|gpu|computer|tooling|debug|test(?:s|ing)?|patch|deployment|repository|program|bug|ai|automation|workflow|performance|verification)\b",
            body,
            re.I,
        )
    ):
        a = "irrelevant"
    if re.match(r"^(?:correction|retract(?:ing|ion))\b", body, re.I):
        raw["kind"] = "correction"
    if re.search(
        r"\b(?:rumou?r has it|repeating|i hear|haven['’]t (?:tested|tried|run))\b",
        body,
        re.I,
    ):
        raw["kind"] = "repeat"
    if raw["kind"] == "repeat" and a != "irrelevant":
        a = "background"
    target = (
        options.get(raw["target"])
        if a in ("strengthens", "challenges", "background")
        else None
    )
    equivalent = obvious_match(body, list(options.values()))
    if a == "background" and not target and raw["kind"] == "repeat":
        # Repeated claims may be useful context but never get ranking credit.
        plausible = [p for p in options.values() if alignment(body, p) >= 2]
        if len(plausible) == 1:
            target = plausible[0]
    if equivalent and a != "irrelevant":
        target = equivalent
        if a == "creates":
            a = "strengthens"
        if raw["kind"] == "correction" and a == "strengthens":
            a = "challenges"
    if a in ("strengthens", "challenges") and target is None:
        raise ValueError("No cited question")
    if target:
        if not alignment(body, target):
            if a == "background":
                target = None
            else:
                raise ValueError("Weak evidence link")
    if a == "challenges" and not re.search(
        r"\b(?:correction|retract\w*|same|identical|reran|repeated|reproduced|replicated|retested|rechecked)\b",
        body,
        re.I,
    ):
        a = "strengthens"
    relevant = a != "irrelevant"
    strong = a in ACTIONS[:3]
    if (
        re.search(r"\b(?:vram|gpu|unified memory)\b", body, re.I)
        and re.search(r"\b(?:offline|laptop|local|fit)\b", body, re.I)
        and strong
        and not target
    ):
        raw["category"] = "Local AI"
    result = dict(
        action=a,
        target=target["id"] if target else "",
        category=(target["category"] if target else raw["category"])
        if relevant
        else "",
        secondary="",
        kind=raw["kind"],
        tools=tools if relevant else [],
        evidence=(
            body.strip()
            if len(body.strip()) <= 340 and " ".join(lines) == " ".join(body.split())
            else lines[raw["line"] - 1]
        )
        if relevant
        else "",
        question=(target["question"] if target else raw["question"].strip())
        if strong
        else "",
        addition=raw["addition"].strip() if strong else "",
        challenge=next(iter(target["examples"]), "") if a == "challenges" else "",
        experiment=raw["experiment"].strip()[:230] if a == "creates" else "",
        episode=episode if strong else None,
    )
    return validate(result, body, candidates)
