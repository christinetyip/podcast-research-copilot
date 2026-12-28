# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Isolated warm-hover comparison on synthetic posts only. Use --replay for deterministic fake inference."""

import json
import os
import sys
from pathlib import Path
from unittest.mock import patch
import time

from privacy import article
from smoke import extension_id, main
import install


def exercise(context):
    home = context.new_page()
    home.goto(f"chrome-extension://{extension_id()}/index.html?demo=0")

    def call(action, **args):
        return home.evaluate("r=>api(r)", dict(action=action, demo=False, **args))

    assert call("overview")["total"] == 0
    call("setActive", active=True, automatic=False)
    call("settings", enabled=True)
    worker = next(w for w in context.service_workers if extension_id() in w.url)
    worker.evaluate("""() => {
        globalThis.requests=[];
        chrome.runtime.onMessage.addListener((r,s)=>{
            if (s.url?.startsWith("https://x.com/")) requests.push([r.action,Date.now()]);
        })
    }""")
    feed = context.new_page()
    feed.set_viewport_size(dict(width=1250, height=800))

    # Live answer key. Cases 0–7 each describe a new engineering experiment.
    # Case 2 is cancelled, 8 is unrelated, 9 is hearsay and 10 qualifies 1.
    trial = Path(__file__).resolve().parents[1] / "evaluations"
    fresh = json.loads((trial / "hover-inputs.json").read_text())

    def respond(route):
        if route.request.resource_type != "document":
            return route.abort()
        markup = "<style>article{width:510px;padding:26px;margin:12px;font:18px/1.5 system-ui}</style><main>"
        for i, body in enumerate(
            fresh
            if not replay
            else [
                "I tested RiverKit on a laptop. The app opened in 4 seconds.",
                "I tested NorthKit on a laptop. The app opened in 5 seconds.",
                "I tested EastKit on a laptop. The app opened in 3 seconds.",
                "I tested WestKit on a laptop. The app opened in 2 seconds.",
                "I tested QuillKit offline. It converted 25 notes in 4 seconds.",
                "My workflow paired CanvasNest with MapKit. It exported 5 maps.",
                "I tested JuniperKit on a phone. It dropped frames after 20 seconds.",
                "I ran PebbleKit overnight. It used 500 MB of RAM.",
            ]
        ):
            markup += article(950 + i, body)
        route.fulfill(content_type="text/html", body=markup + "</main>")

    feed.route("**/*", respond)
    feed.goto("https://x.com/home")
    feed.bring_to_front()
    feed.wait_for_timeout(350)
    cdp = context.new_cdp_session(feed)

    def names():
        return " ".join(
            x.get("name", {}).get("value", "")
            for x in cdp.send("Accessibility.getFullAXTree")["nodes"]
        )

    def inspect(i, shortcut=False, cancel=False, cached=False):
        worker.evaluate("requests.length=0")
        feed.mouse.move(950, 700)
        wall = time.time_ns()
        target = feed.locator("article").nth(i)
        target.scroll_into_view_if_needed()
        feed.wait_for_timeout(100)
        target.hover(position=dict(x=100, y=55))
        start = time.monotonic()
        if shortcut:
            feed.keyboard.press("Alt+x")
        else:
            feed.wait_for_timeout(1250)
            if not cached:
                assert not call("get", id=str(950 + i))
            if cancel:
                feed.keyboard.press("Escape")
                feed.wait_for_timeout(600)
                assert not call("get", id=str(950 + i))
                cancelled = [
                    json.loads(line)
                    for line in trace.read_text().splitlines()
                    if line.strip()
                ]
                print(
                    "Cancelled without an entry, completed generation ms",
                    [
                        round((b - a) / 1e6)
                        for k, a, b in cancelled
                        if a >= wall and k == "model_call"
                    ],
                    flush=True,
                )
                return
        opened = None
        while time.monotonic() - start < 70:
            text = names()
            if "Post context" in text and opened is None:
                opened = time.monotonic()
            if not replay:
                if (
                    opened is not None
                    and "✓ Saved" in text
                    and any(
                        k in text
                        for k in (
                            "Open pitch",
                            "No podcast angle",
                            "Background for later",
                            "Analysis couldn’t",
                            "No active pitch",
                        )
                    )
                ):
                    now = time.monotonic()
                    post = call("get", id=str(950 + i))
                    events = [
                        json.loads(line)
                        for line in trace.read_text().splitlines()
                        if line.strip()
                    ]
                    calls = [
                        round((b - a) / 1e6)
                        for k, a, b in events
                        if a >= wall and k == "model_call"
                    ]
                    if cached:
                        assert not calls
                    data = post.get("editorial", {})
                    print(
                        json.dumps(
                            dict(
                                case=i,
                                cached=cached,
                                action=data.get("action", post["status"]),
                                kind=data.get("kind"),
                                tools=data.get("tools"),
                                question=data.get("question", ""),
                                angle=data.get("addition", ""),
                                pitch=post.get("pitchId"),
                                episode=(data.get("episode") or {}).get("id"),
                                generations=calls,
                                open_ms=round((opened - start) * 1000),
                                after_ms=round((now - opened) * 1000),
                                startup=[
                                    round((b - a) / 1e6)
                                    for k, a, b in events
                                    if k == "startup" and a >= wall
                                ],
                            )
                        ),
                        flush=True,
                    )
                    feed.keyboard.press("Escape")
                    feed.wait_for_timeout(250)
                    return
                feed.wait_for_timeout(15)
                continue
            if "✓ Saved" in text and "Can we reproduce" in text:
                assert opened is not None
                visible = time.monotonic()
                observed = time.time_ns()
                post = call("get", id=str(950 + i))
                assert (
                    post["status"] == "ready"
                    and post["product"]
                    and post["product"] in post["body"]
                )
                events = [
                    json.loads(line)
                    for line in trace.read_text().splitlines()
                    if line.strip()
                ]
                stages = [(k, a, b) for k, a, b in events if a >= wall]
                requests = worker.evaluate("requests")

                def marks(key):
                    return [t for action, t in requests if action == key]

                assert len(marks("capture")) == 1
                assert sum(k == "extraction" for k, _, _ in stages) == 1
                if replay and i >= 3:
                    assert any(k == "offer" for k, _, _ in stages)
                if not shortcut:
                    assert len(marks("preview")) == 1
                    lead = marks("capture")[0] - marks("preview")[0]
                    assert 1100 <= lead <= 1350, lead
                polls = marks("panel")
                if replay and i == 3:
                    assert len(polls) >= 2 and 85 <= polls[1] - polls[0] < 220, polls
                ready = next(b for k, a, b in stages if k == "publish")
                captured = next(a for k, a, b in stages if k == "capture")
                first_work = next(a for k, a, b in stages if k == "lookup")
                requested = next(
                    (a for k, a, b in stages if k in ("offer", "offer_skipped")),
                    captured,
                )
                print(
                    "lead ms",
                    lead if not shortcut else 0,
                    "until retrieval ms",
                    round((first_work - requested) / 1e6, 1),
                    "poll intervals ms",
                    [b - a for a, b in zip(polls, polls[1:])][:4],
                )
                print(
                    "Stage durations (ms, nested)",
                    [(k, round((b - a) / 1e6, 1)) for k, a, b in stages],
                    "post-commit display lag (ms)",
                    round((observed - max(ready, captured)) / 1e6),
                    "panel reads",
                    len(polls),
                    flush=True,
                )
                print(
                    i,
                    post["product"],
                    post["topics"],
                    "panel ms",
                    round(1000 * (opened - start)),
                    "to analysis ms",
                    round(1000 * (visible - opened)),
                    flush=True,
                )
                feed.keyboard.press("Escape")
                feed.wait_for_timeout(160)
                return
            feed.wait_for_timeout(40)
        raise AssertionError((text[-370:], call("get", id=str(950 + i))))

    inspect(0, True)
    inspect(1, replay)
    inspect(2, cancel=True)
    for i in range(3, 8 if replay else len(fresh)):
        inspect(i)
    if not replay:
        inspect(1, cached=True)
    assert call("overview")["total"] == (7 if replay else len(fresh) - 1)


if __name__ == "__main__":
    replay = "--replay" in sys.argv
    if not replay and not os.getenv("FLINT_LAUNCHER"):
        raise SystemExit("Set FLINT_LAUNCHER for live inference or use --replay")
    print("SIMULATED inference" if replay else "LIVE inference", flush=True)
    command = install.command
    register = install.register

    def timed_host(directory, profile):
        global trace
        trace = profile / "timing.jsonl"
        args = command(offline=True)
        args[-1:] = [
            str(Path(__file__).with_name("hover_profile.py").resolve()),
            "replay" if replay else "live",
        ]
        with patch.object(install, "command", return_value=args):
            return register(directory, profile)

    with patch("smoke.register", timed_host):
        main(exercise, live=not replay)
