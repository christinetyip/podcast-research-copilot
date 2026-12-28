"""Shared rules for the extraction prompt and the local search index."""

import re


def named_tools(values):
    """Conservative display filter for machine suggestions only. Local aliases win."""
    for value in values:
        if value.casefold() in {
            "code",
            "laptop",
            "desktop",
            "server",
            "source code",
            "gpu layers",
            "operating system",
        }:
            continue
        if (
            value.islower()
            and " " in value
            and re.search(
                r"\b(?:tests?|builds?|databases?|models?|agents?|reviews?|responses?|mocks?|regressions?|sketches?|files?|applications?|tools?|contracts?)$",
                value,
            )
        ):
            continue
        yield value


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
                "coding agent",
                "coding agents",
                "design sliders",
                "assistant",
                "checkpoint",
                "api call",
                "autoresearch loop",
                "faster reference project",
                "widget load time",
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
