# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Isolated native bridge → X content script → episode idea. All sources are invented."""

import json
import os
import time
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import smoke
from privacy import article

from copilot.catalogue import SAMPLE
from copilot.store import Store

register = smoke.register
QUESTION = "Does a second model catch bugs your coding agent misses?"
ADDITION = "A reviewer found three race conditions, but a fresh context alone might explain the improvement."
BODY = "I let Opus write the patch. Astra spotted three race conditions during review. Tried Sable too."
COLORS = {
    "light": ("#fff", "#111419", "#536471", "#e9ecf0"),
    "dark": ("#050505", "#e7e9ea", "#898e94", "#2f3336"),
}


def fixture(directory, archive):
    register(directory, archive)
    db = Store(archive / "archive.sqlite")
    now = int(time.time())

    def seed(i, name, handle, body, tools, evidence, addition, action, age):
        source = {
            "id": str(i),
            "handle": handle,
            "author": name,
            "body": body,
            "published": now - age,
            "seen": now,
            "inspected": True,
            "keep": True,
        }
        result = {
            # Simulate the personal live header in this isolated synthetic profile.
            "origin": "live" if i == 804 else "authored",
            "action": action,
            "category": "Verification",
            "question": QUESTION if action == "creates" else "",
            "evidence": evidence,
            "kind": "firsthand",
            "tools": tools,
            "addition": addition,
            "experiment": "Give both reviewers the same failing patch under a fixed time budget.",
        }
        if action == "creates":
            reference = next(
                ep for ep in json.loads(SAMPLE.read_text()) if ep["id"] == "EP03"
            )
            result["episode"] = {
                "id": reference["id"],
                "title": reference["title"],
                "url": reference["url"],
                "passage": reference["practices"][0],
            }
        if action == "strengthens":
            result["target"] = "801"
        db.ingest(source, result)

    seed(
        801,
        "Maya Ito",
        "mayabuilds",
        "Astra caught my flaky lock test during a second review.",
        ["Astra"],
        "Astra caught my flaky lock test",
        "A fresh review found a missed lock failure.",
        "creates",
        600,
    )
    seed(
        802,
        "Leo Park",
        "leoparkdev",
        "Astra found a serialization bug with fresh context.",
        ["Astra"],
        "Astra found a serialization bug",
        "The reviewer had no access to the first model’s reasoning.",
        "strengthens",
        400,
    )
    seed(
        803,
        "Rina Bell",
        "rinaio",
        "Another review by Opus found two stale flags.",
        ["Opus"],
        "Opus found two stale flags",
        "A single model also found errors on a second pass.",
        "strengthens",
        3 * 86400,
    )
    seed(
        804,
        "Eli Chen",
        "elicode",
        BODY,
        ["Opus", "Astra"],
        "Astra spotted three race conditions during review",
        ADDITION,
        "strengthens",
        200,
    )
    db.close()


def synthetic_page(theme):
    bg, ink, soft, rule = COLORS[theme]
    card = (
        article(804, BODY, account="elicode")
        .replace("/example/status/", "/elicode/status/")
        .replace("Test Author", "Eli Chen")
    )
    return f"""<!doctype html><meta charset="utf-8"><style>
    *{{box-sizing:border-box}}body{{margin:0;background:{bg};color:{ink};font:16px/1.5 Arial,sans-serif}}
    main{{width:min(94vw,600px);margin:0 0 0 max(3%,calc(50vw - 460px));border-inline:1px solid {rule};min-height:100vh}}
    article,section,h4{{padding:22px;border-bottom:1px solid {rule};margin:0}}
    h4,aside{{font-size:13px;font-weight:600;letter-spacing:.2px;color:{soft}}}
    article{{font-size:18px}}
    a{{color:{ink};text-decoration:none;font-weight:bold}}
    time{{display:none}}
    [data-testid="User-Name"]{{display:flex;align-items:center;margin-bottom:14px}}
    [data-testid="User-Name"]:before{{content:'EC';display:grid;place-items:center;background:#bfd7d4;color:#214e50;font:bold 14px Arial;border-radius:50%;width:40px;height:40px;margin-right:12px}}
    [data-testid="User-Name"]:after{{content:'@elicode · 3m';color:{soft};font-size:15px;margin-left:10px}}
    aside{{margin-top:24px}}
    section{{color:{soft}}}section b{{line-height:2}}
    </style>
    <main><h4>Podcast Research Copilot · Synthetic X feed · Authored examples</h4>
    {card}
    <section><b>Maya Ito</b>　@mayabuilds · 10m<br>Astra caught my flaky lock test during a second review.</section>
    <section><b>Leo Park</b>　@leoparkdev · 12m<br>Astra found a serialization bug with fresh context.</section>
    </main>"""


def exercise(context):
    home = context.new_page()
    home.goto(f"chrome-extension://{smoke.extension_id()}/index.html?demo=0")

    def call(action, **kw):
        return home.evaluate("r=>api(r)", dict(action=action, demo=False, **kw))

    call("setActive", active=True, automatic=False)
    assert call("overview")["total"] == 4
    home.locator(".coverage").get_by_text("4 saved X posts").wait_for(timeout=5000)

    # The panel sends both the inspected post ID and the selected tool.
    # A tool link should show every matching post, even when opened in a new tab.
    with context.expect_page(timeout=5000) as popup:
        call("open", id="804", tool="Astra")
    filtered = popup.value
    filtered.set_default_timeout(4000)
    filtered.get_by_role("button", name="× Astra", exact=True).wait_for()
    assert set(
        filtered.locator("article[data-id]").evaluate_all(
            "rows => rows.map(row => row.dataset.id)"
        )
    ) == {"801", "802", "804"}
    filtered.get_by_role("button", name="Clear filters").click()
    filtered.locator('article[data-id="803"]').wait_for()
    filtered.go_back()
    filtered.get_by_role("button", name="× Astra", exact=True).wait_for()
    filtered.close()
    print("PASS tool link opens filtered posts, clears and restores on Back")

    def check_theme(theme):
        feed = context.new_page()
        feed.set_viewport_size({"width": 1200, "height": 720})
        feed.route(
            "**/*",
            lambda r: (
                r.fulfill(
                    content_type="text/html; charset=utf-8", body=synthetic_page(theme)
                )
                if r.request.resource_type == "document"
                else r.abort()
            ),
        )
        feed.goto("https://x.com/home")
        feed.bring_to_front()
        feed.wait_for_timeout(300)
        cdp = context.new_cdp_session(feed)

        def tree():
            return cdp.send("Accessibility.getFullAXTree")["nodes"]

        def wait(label, role=None):
            end = time.monotonic() + 6
            while time.monotonic() < end:
                nodes = tree()
                for v in nodes:
                    if label in v.get("name", {}).get("value", "") and (
                        not role or v["role"]["value"] == role
                    ):
                        return v
                feed.wait_for_timeout(60)
            raise AssertionError(
                (label, [v.get("name", {}).get("value", "") for v in nodes][-55:])
            )

        def box(node):
            return cdp.send(
                "DOM.getBoxModel", {"backendNodeId": node["backendDOMNodeId"]}
            )["model"]["border"]

        def click(label):
            b = box(wait(label, "button"))
            feed.mouse.click((b[0] + b[4]) / 2, (b[1] + b[5]) / 2)

        feed.locator('[data-testid="tweetText"]').first.hover()
        wait(QUESTION, "heading")
        wait(ADDITION)
        wait("Podcast", "StaticText")
        wait("Who else mentioned Astra")
        wait("Pitch contributors")
        wait("EP03", "link")
        wait("✓ Saved")
        assert "Superlinear" not in repr(tree())
        assert not any(
            "Flint 1.1" in node.get("name", {}).get("value", "") for node in tree()
        )
        assert any(
            p["name"] == "pressed" and p["value"]["value"] == "true"
            for p in wait("Astra", "button")["properties"]
        )
        for w, h in [(1200, 720), (1366, 768), (960, 600), (390, 760)]:
            feed.set_viewport_size({"width": w, "height": h})
            feed.wait_for_timeout(160)
            b = box(wait("Post context", "dialog"))
            assert min(b) >= 0 and max(b[::2]) <= w and max(b[1::2]) <= h
            assert (
                box(wait(ADDITION, "button"))[5] <= box(wait("Open pitch", "button"))[1]
            )
            if os.environ.get("PANEL_SHOTS") and w == 1200:
                feed.screenshot(
                    path=Path(os.environ["PANEL_SHOTS"]) / f"podcast-panel-{theme}.png"
                )
        feed.set_viewport_size({"width": 1200, "height": 720})
        feed.wait_for_timeout(200)
        click("Opus")
        wait("Who else mentioned Opus")
        feed.wait_for_timeout(1450)
        wait("Who else mentioned Opus")
        wait("No matches")
        wait(QUESTION, "heading")
        click("Pitch contributors")
        click("Rina Bell")
        wait("View on X", "link")
        click("← Context")
        click("Pitch contributors")
        with context.expect_page(timeout=5000) as popup:
            click("Open pitch")
        detail = popup.value
        assert parse_qs(urlparse(detail.url).query)["pitch"] == ["801"]
        if theme == "dark":
            detail.set_viewport_size({"width": 390, "height": 760})
        back = detail.get_by_role("button", name="← Dashboard")
        back.wait_for(timeout=5000)
        assert back.bounding_box()["y"] < detail.locator("h1").bounding_box()["y"]
        back.click(timeout=5000)
        detail.locator(".coverage").wait_for(timeout=5000)
        assert "pitch" not in parse_qs(urlparse(detail.url).query)
        assert detail.locator("h1").inner_text() == "Episode ideas"
        detail.close()
        feed.bring_to_front()
        if theme == "dark":
            click("Add a tool or model")
            wait("Name in the post", "textbox")
            feed.keyboard.type("Sable")
            feed.keyboard.press("Enter")
            wait("Who else mentioned Sable")
            wait(QUESTION, "heading")
        click("Remove @elicode")
        wait("Remove from archive", "button")
        click("Cancel")
        assert call("get", id="804")
        feed.keyboard.press("Escape")
        assert not any(n.get("role", {}).get("value") == "dialog" for n in tree())
        feed.close()
        print(
            "PASS",
            theme,
            "X, 4 sizes, pitch/tool separation, manual selection, evidence, deep link, local add, removal cancel",
        )

    for theme in COLORS:
        check_theme(theme)

    replay = context.new_page()
    replay.set_default_timeout(5000)
    replay.goto(f"chrome-extension://{smoke.extension_id()}/feed.html")
    replay.bring_to_front()
    assert not replay.locator("aside, [data-post], #update, #before").count()
    browser = replay.locator('article[data-id="1005"]')
    browser.hover()
    countdown = replay.get_by_text("Save & open", exact=False)
    countdown.wait_for()
    replay.keyboard.press("Escape")
    assert not countdown.count()
    replay.locator(".intro").hover()
    browser.hover()
    replay.wait_for_timeout(1200)
    assert countdown.count() and not replay.locator(".panel").count()
    replay.locator(".episode").wait_for()
    assert "EP18" in replay.locator(".episode").inner_text()
    assert "Authored" in replay.locator(".panel .status").inner_text()
    assert "Superlinear" not in replay.locator(".panel").inner_text()
    replay.keyboard.press("Escape")
    replay.locator('article[data-id="5001"]').hover()
    replay.keyboard.press("Alt+x")
    replay.locator(".story h3").wait_for()
    assert "No podcast angle" in replay.locator(".story h3").inner_text()
    assert "Open saved post" in replay.locator(".foot").inner_text()
    assert not replay.locator(".episode,.people,.story h2").count()
    with context.expect_page(timeout=5000) as popup:
        replay.locator(".archive").click()
    assert parse_qs(urlparse(popup.value.url).query)["id"] == ["5001"]
    print(
        "PASS offline demo disclosure, episode reference, no pitch for irrelevant post, saved-post link"
    )

    # Inject deterministic status transitions on the isolated extension demo tab only.
    replay.keyboard.press("Escape")
    replay.evaluate("""()=>{
      const send=chrome.runtime.sendMessage.bind(chrome.runtime);
      window.condition='pending';
      chrome.runtime.sendMessage=async request=>{
        const reply=await send(request);
        if(request.action==='panel' && reply.value)reply.value.post.status=window.condition;
        return reply;
      }
    }""")
    for condition, heading in [
        ("pending", "Waiting for Flint"),
        ("running", "Looking for an episode angle"),
        ("failed", "Analysis couldn’t finish"),
        ("offline", "Analysis is off"),
    ]:
        replay.evaluate("value=>window.condition=value", condition)
        demo_post = replay.locator('article[data-id="1005"]')
        demo_post.focus()
        replay.keyboard.press("Enter")
        replay.locator(".story h3").wait_for()
        assert heading in replay.locator(".story h3").inner_text()
        assert replay.locator(".track").is_visible() == (
            condition in {"pending", "running"}
        )
        assert "Open saved post" in replay.locator(".foot").inner_text()
        replay.keyboard.press("Escape")
        assert demo_post.evaluate("node=>node===document.activeElement")
    print(
        "PASS pending, running, failed, disabled analysis states, keyboard focus return"
    )


if __name__ == "__main__":
    with patch.object(smoke, "register", fixture):
        smoke.main(exercise)
