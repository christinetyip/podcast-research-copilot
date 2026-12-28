"""Shared rules for the extraction prompt and the local search index."""

import re

CATEGORIES = (
    "AI development",
    "Local inference",
    "Hardware",
    "Software engineering",
    "Research",
    "Marketing",
    "Content creation",
    "Product design",
    "Business opportunities",
    "Society & policy",
    "Arts & entertainment",
    "Other",
)


def topic_supported(body, label):
    """A nearby document is a retrieval hint, not evidence for a new name."""
    if not label.strip():
        return False
    if re.search(r"(?<!\w)" + re.escape(label) + r"(?!\w)", body, re.IGNORECASE):
        return True

    def stems(text):
        return {
            word.removesuffix("s") for word in re.findall(r"\b\w+\b", text.casefold())
        }

    source = stems(body)
    # A shared task word cannot justify importing a different named entity.
    for token in re.findall(r"\b\w+\b", label):
        if (
            any(c.isupper() for c in token)
            and token.casefold().removesuffix("s") not in source
        ):
            return False
    generic = {
        "with",
        "from",
        "using",
        "about",
        "this",
        "that",
        "into",
        "over",
        "your",
        "post",
        "model",
        "workflow",
        "tool",
        "release",
        "update",
        "what",
        "have",
        "their",
        "they",
        "more",
        "used",
        "test",
        "testing",
        "result",
        "work",
    }
    terms = {w for w in stems(label) - generic if len(w) >= 4}
    return bool(terms) and len(terms & source) * 2 >= len(terms)


ANNOUNCEMENT = re.compile(
    r"^(?:we(?:['’]re| are)? (?:releasing|released|launching|launched|shipping)|"
    r"announcing|just launched)\s+(.+)",
    re.IGNORECASE,
)


def one_off(name, phrase):
    # Conservative guard for old records that predate the practice classifier.
    return any(
        re.match(
            r"^(?:I |We )?(?:fed|found|downloaded|torrented|bought|watched|achieved|scored|reached)\b",
            value.strip(),
            re.I,
        )
        and not re.search(
            r"\b(?:by|before|after|instead of|each|every|then|whenever)\b", value, re.I
        )
        for value in (name, phrase)
    )


def mentioned(values, body):
    """Keep distinct literal source spans, preserving the original spelling."""
    tools = {}
    for value in values:
        name = value.strip()
        if (
            not 1 < len(name) <= 80
            or len(name.split()) > 7
            or name.endswith((".", "!", "?"))
            or name.casefold()
            in {
                "ci",
                "cd",
                "dlc",
                "game",
                "book",
                "classifier",
                "test",
                "benchmark",
                "kanban board",
                "task list",
                "version control",
                "app",
                "software",
                "hardware",
                "ai",
                "llm",
                "model",
                "tool",
                "agent",
                "harness",
                "gpu",
                "api",
                "agents",
                "tools",
                "models",
                "none",
                "unknown",
            }
        ):
            continue
        match = re.search(r"(?<![\w@-])" + re.escape(name) + r"(?![\w-])", body, re.I)
        if match:
            tools.setdefault(name.casefold(), match.group())
    return list(tools.values())[:6]


OWNER = re.compile(r"@[A-Za-z0-9_]{1,15}['’]s\s+", re.I)


def workflow_tools(primary, proposed, body):
    """Resolve candidate names to original spans, without attributing tools to creators."""

    def clean(name):
        name = (
            OWNER.sub("", name.strip(), count=1)
            if OWNER.match(name.strip())
            else name.strip()
        )
        if not name or len(name) > 80:
            return ""
        if name.startswith("@") and (
            " " in name or name.casefold() not in body.casefold()
        ):
            name = name[1:]
        # A handle by itself often denotes the author. Retain handle-only
        # tools when there is explicit usage or possessive context.
        if re.fullmatch(r"@?[A-Za-z0-9_]{1,15}", name):
            handle = "@" + name.lstrip("@")
            if handle.casefold() in body.casefold() and not mentioned(
                [name.lstrip("@")], body
            ):
                if not re.search(
                    r"(?:@[\w]+['’]s|\b(?:use|using|used|via|with|in|through|tested|trying|running|on|to|and))\s+"
                    + re.escape(handle)
                    + r"(?![\w’'])",
                    body,
                    re.I,
                ):
                    return ""
                name = handle
        return name

    # Tool handles can be omitted by the model as creator credits. Recover
    # only a direct software-use construction, never a generic social mention.
    handles = re.findall(
        r"\b(?:version control(?:ling)? (?:done )?(?:by|with)|powered by|connected to|integrated with|built using)"
        r"\s+@[a-z0-9_]{1,15}['’]s\s+(@[a-z0-9_]{1,15})(?![\w’'])",
        body,
        re.I,
    )
    tools = mentioned([clean(name) for name in [*proposed, *handles]], body)
    primary = next(iter(mentioned([clean(primary)], body)), "")
    if primary:
        parts = re.split(
            r"\s+(?:with|connected to|and|using|via|\+)\s+", primary, flags=re.I
        )
        names = {t.casefold() for t in tools}
        if len(parts) > 1 and all(part.casefold() in names for part in parts):
            tools = [name for name in tools if name.casefold() != primary.casefold()]
            primary = parts[0]
    # Prefer the complete source name over a partial copy of the same span.
    names = mentioned([primary, *tools], body)

    def full(name):
        return max(
            (
                n
                for n in names
                if n.casefold().startswith(name.casefold() + " ")
                and not re.search(
                    r"(?<![\w@-])" + re.escape(name) + r"(?![\w-])",
                    re.sub(re.escape(n), "", body, flags=re.I),
                    re.I,
                )
            ),
            key=len,
            default=name,
        )

    return full(primary) if primary else "", mentioned([full(n) for n in names], body)
