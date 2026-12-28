"""Written, fictional examples for a deterministic offline demonstration."""

EP18 = dict(
    id="EP18",
    title="Make Apps Up to 14x Faster with Coding Agents: Learn from T3 Code and Autoresearch",
    url="https://www.youtube.com/watch?v=UxOf6LAY0mQ",
    passage="We used a faster reference project and improved the existing Electron app without a rewrite.",
)


def examples():
    rows = []

    def add(
        pid,
        author,
        body,
        category,
        tools,
        q,
        why,
        test="",
        target="",
        kind="firsthand",
        challenge="",
        episode=None,
    ):
        action = (
            ("challenges" if challenge else "strengthens")
            if target
            else ("creates" if q else "irrelevant")
        )
        rows.append(
            dict(
                id=str(pid),
                author=author,
                handle=author.lower().replace(" ", ""),
                age=100 if pid == 1006 else 52000 - len(rows) * 5400,
                body=body,
                result=dict(
                    action=action,
                    target=str(target),
                    origin="authored",
                    category=category,
                    tools=tools,
                    question=q,
                    addition=why,
                    evidence=body if q else "",
                    kind=kind,
                    experiment=test,
                    challenge=challenge,
                    episode=episode,
                ),
            )
        )

    q = "When is a rewrite worth an agent’s time?"
    add(
        1001,
        "Maya Ito",
        "I gave an agent two hours to optimize our Rust parser. Median import time went from 8 seconds to 5.",
        "Speed",
        ["Rust"],
        q,
        "An agent got a 3-second improvement without leaving Rust. That gives a rewrite a concrete target.",
        "Give both approaches two hours on the same parser. Compare identical imports and verify output.",
        episode=EP18,
    )
    add(
        1002,
        "Leo Park",
        "I ported a Rust project to Blood. The build got faster but the app barely moved.",
        "Speed",
        ["Blood", "Rust"],
        q,
        "Leo’s build improved more than runtime. Which wait do our listeners actually want to cut?",
        target=1001,
    )
    add(
        1003,
        "June Lin",
        "Our Blood port found three bugs in the Rust implementation. We had to update the benchmark fixture.",
        "Speed",
        ["Blood", "Rust"],
        q,
        "The port caught bugs, so correctness belongs on the scorecard alongside speed.",
        target=1001,
    )
    add(
        1005,
        "Nia Lake",
        "We wrote a browser in Blood. On our screenshot suite it ran four times faster than headless Chromium.",
        "Speed",
        ["Blood", "Chromium"],
        q,
        "The 4× result compares two browsers. It leaves open whether switching languages beats optimizing the same code.",
        target=1001,
        episode=EP18,
    )
    add(
        1006,
        "Maya Ito",
        "Correction on the Rust parser. After clearing both caches, the old and optimized versions both took 8 seconds.",
        "Speed",
        ["Rust"],
        q,
        "Maya’s cold-cache rerun erased the reported gain. Start with a cache-controlled test.",
        target=1001,
        kind="correction",
        challenge="The reported 3-second improvement did not survive a cold-cache rerun.",
    )
    add(
        3001,
        "Kai Chen",
        "Opus passed every test. Astra reviewed the diff and caught a retry that could bill twice.",
        "Verification",
        ["Opus", "Astra"],
        "Which bugs deserve a second model’s review?",
        "A second model spotted a double charge the test suite missed. Could a targeted invariant have caught it sooner?",
        "Hide a retry bug in three patches. Compare a second review against a test for exactly one charge.",
    )
    add(
        2002,
        "Jo Lane",
        "Our coding agents now checkpoint after every tool call. Restarting recovers the plan but sometimes repeats a write.",
        "Orchestration",
        [],
        "What should an agent remember after a crash?",
        "Recovering a plan is easier than knowing which writes already happened.",
        "Interrupt a task immediately after a file write. Check for duplicate effects after recovery.",
    )
    add(5001, "Sam Deen", "The bakery on the corner opens at eight.", "", [], "", "")
    return rows
