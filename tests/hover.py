# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Use the real extension, an isolated native bridge and intercepted X documents."""

from datetime import datetime, timezone

from privacy import article
from smoke import extension_id, main


def exercise(context):
    home = context.new_page()
    home.goto(f"chrome-extension://{extension_id()}/index.html?demo=0")

    def call(action, **kw):
        return home.evaluate("r=>api(r)", dict(action=action, demo=False, **kw))

    call("setActive", active=True)
    assert not call("overview")["automatic"]
    feed = context.new_page()

    def mock(route):
        if route.request.resource_type != "document":
            return route.abort()
        stamp = datetime.now(timezone.utc).isoformat()
        card = f"""<article data-testid="tweet">
        <div data-testid="User-Name"><a href="/example"><span>Test Author</span></a></div>
        <div data-testid="tweetText">Standalone text</div>
        <a href="/example/status/555"><time datetime="{stamp}">Today</time></a>
        </article>"""
        route.fulfill(
            content_type="text/html",
            body="<style>article{width:440px;padding:24px;margin:20px}</style><main>"
            + card
            + article(556)
            + article(557)
            + "</main>",
        )

    feed.route("**/*", mock)
    feed.goto("https://x.com/example/status/555")
    feed.bring_to_front()
    feed.wait_for_timeout(500)
    cdp = context.new_cdp_session(feed)

    def has(text):
        return any(
            text in x.get("name", {}).get("value", "")
            for x in cdp.send("Accessibility.getFullAXTree")["nodes"]
        )

    def hover(i):
        feed.locator("article").nth(i).hover(position={"x": 120, "y": 54})
        feed.wait_for_timeout(150)
        assert has("Save & open")

    hover(1)
    feed.mouse.move(900, 620)
    feed.wait_for_timeout(2150)
    assert call("overview")["total"] == 0
    hover(2)
    feed.keyboard.press("Escape")
    assert not has("Save & open")
    hover(1)
    feed.mouse.wheel(0, 200)
    feed.wait_for_timeout(250)
    assert not has("Save & open")
    hover(0)
    feed.wait_for_timeout(1120)
    assert not call("get", id="555")
    feed.wait_for_timeout(480)
    assert has("Post context")
    p = call("get", id="555")
    assert p["body"] == "Standalone text" and p["kept"] and not p["bookmarked"]
    feed.keyboard.press("Escape")
    hover(1)
    feed.keyboard.press("Alt+x")
    feed.wait_for_timeout(550)
    assert call("get", id="556")["kept"] and call("overview")["total"] == 2
    feed.keyboard.press("Escape")
    hover(2)
    feed.evaluate(
        "document.querySelectorAll('article')[2].setAttribute('data-protected','true')"
    )
    feed.wait_for_timeout(2200)
    assert not call("get", id="557")
    print(
        "PASS hover countdown, cancellation, status page, protected change and instant shortcut"
    )
    frame = """<div role="link" data-slot="embedded-tweet-frame" data-href="/inner/status/2135415556492710395">
      <a aria-hidden="true" href="/inner/status/2135415556492710395"></a>
      <article><div dir="auto">Embedded author</div><span dir="ltr">@inner</span>
      <div lang="en" dir="auto">This is the quoted post</div></article></div>"""
    feed.evaluate(
        "html=>document.querySelector('main').innerHTML=html",
        article(558, "Outer comment" + frame),
    )
    feed.wait_for_timeout(300)
    root = feed.locator("main > article")
    root.hover(position={"x": 120, "y": 54})
    feed.wait_for_timeout(1050)
    quoted = feed.locator("[lang=en]")
    quoted.hover()
    feed.wait_for_timeout(1050)
    assert not call("get", id="558") and not call("get", id="2135415556492710395")
    feed.wait_for_timeout(1350)
    q = call("get", id="2135415556492710395")
    assert (
        q
        and q["body"] == "This is the quoted post"
        and q["handle"] == "inner"
        and q["kept"]
    )
    assert not call("get", id="558") and has("Post context")
    feed.keyboard.press("Escape")
    feed.mouse.move(900, 600)
    quoted.hover()
    feed.keyboard.press("Alt+x")
    feed.wait_for_timeout(400)
    assert has("Post context") and not call("get", id="558")
    feed.keyboard.press("Escape")
    feed.evaluate(
        "document.querySelector('[data-slot]').dataset.href='/other/status/999'"
    )
    feed.mouse.move(900, 600)
    quoted.hover()
    feed.keyboard.press("Alt+x")
    feed.wait_for_timeout(300)
    assert (
        not has("Post context")
        and not call("get", id="558")
        and not call("get", id="999")
    )
    print(
        "PASS nested quote, outer-to-inner timer reset, conflicting identity and Option+X"
    )
    home.goto(f"chrome-extension://{extension_id()}/index.html?demo=1")
    home.bring_to_front()
    home.locator(".lead [data-action=brief]").click(timeout=5000)
    home.locator("[data-action=ask]").first.click()
    assert home.locator("select[name=scope]").input_value() == "here"
    print("PASS pitch drilldown and Ask scope")


if __name__ == "__main__":
    main(exercise)
