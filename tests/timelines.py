# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Exercise real Chrome content scripts across routes using local synthetic cards."""

from smoke import extension_id, main

TREND = "/i/trending/1900000000000000001"
POST = "1900000000000000002"
QUOTE = "1900000000000000003"
PATH = f"/author/status/{POST}"
CARD = f"""<div role="link" data-navigation-stop data-href="{PATH}">
 <a aria-hidden="true" tabindex="-1" href="{PATH}"></a>
 <article><div data-post-avatar="true"></div>
 <div><a href="/author"><div dir="auto">Original Author</div></a>
 <a href="/author"><span dir="ltr">@author</span></a>
 <a href="{PATH}" data-base-ui-tooltip-trigger id="stamp">Dec 26</a></div>
 <div dir="auto" lang="en"><span id="body">A browser from scratch.\n\nIt works with screenshots.</span>
 <button>Show more</button></div>
 <div role="group" aria-label="Video"><video width="150" height="50"></video></div>
 <div role="link" data-slot="embedded-tweet-frame" data-href="/inner/status/{QUOTE}">
 <article><div dir="auto">Inner Author</div><span dir="ltr">@inner</span>
 <div lang="en" dir="auto">The embedded post</div></article></div></article></div>"""


def exercise(context):
    home = context.new_page()
    home.goto(f"chrome-extension://{extension_id()}/index.html?demo=0")

    def call(action, **args):
        return home.evaluate("r=>api(r)", dict(action=action, demo=False, **args))

    call("setActive", active=True, automatic=False)
    feed = context.new_page()
    feed.route(
        "**/*",
        lambda route: (
            route.fulfill(
                content_type="text/html",
                body=f'<main style="width:470px">{CARD}</main>',
            )
            if route.request.resource_type == "document"
            else route.abort()
        ),
    )
    feed.goto("https://x.com" + TREND)
    feed.bring_to_front()
    feed.wait_for_timeout(340)
    session = context.new_cdp_session(feed)

    # Observe the real boundary before the native host. A zero database count
    # alone cannot tell us whether a rejected post was already previewed.
    worker = next(w for w in context.service_workers if extension_id() in w.url)
    worker.evaluate("""() => {
        globalThis.testTransfers = []
        chrome.runtime.onMessage.addListener((msg, sender) => {
            if (sender.url?.startsWith('https://x.com/') &&
                ['preview','capture'].includes(msg.action))
                testTransfers.push([msg.action,msg.post.id])
        })
    }""")

    def transfers():
        return worker.evaluate("globalThis.testTransfers")

    def has(label):
        feed.wait_for_timeout(120)
        return any(
            label in n.get("name", {}).get("value", "")
            for n in session.send("Accessibility.getFullAXTree")["nodes"]
        )

    def change(path, html=CARD):
        feed.mouse.move(900, 510)
        feed.evaluate(
            """([path,html])=>{
          history.pushState({},'',path);
          document.querySelector('main').innerHTML=html;
        }""",
            [path, html],
        )
        feed.wait_for_timeout(140)

    body = feed.locator("#body")
    body.hover()
    assert has("Save & open · @author"), "no countdown on the Trending text"
    feed.wait_for_timeout(1630)
    assert has("Post context")
    assert transfers() == [["preview", POST], ["capture", POST]], transfers()
    post = call("get", id=POST)
    assert post["body"] == "A browser from scratch.\n\nIt works with screenshots.", (
        post["body"]
    )
    assert post["handle"] == "author" and call("overview")["total"] == 1
    feed.keyboard.press("Escape")
    feed.get_by_text("The embedded post").hover()
    assert has("Save & open · @inner")
    feed.keyboard.press("Alt+x")
    assert has("Post context") and call("get", id=QUOTE)["body"] == "The embedded post"
    feed.keyboard.press("Escape")
    print(
        "PASS Trending on initial load, actual hover save, separate quote via Option+X",
        flush=True,
    )

    for path in [
        "/",
        "/home",
        "/author/media",
        "/author/highlights",
        "/author/likes",
        "/search?q=browser",
        "/explore",
        "/explore/tabs/trending",
        "/i/topics/123",
        "/i/events/123",
        "/i/status/" + POST,
        PATH + "/quotes",
        "/i/lists/123",
        "/i/bookmarks",
        "/author",
        "/author/with_replies",
        PATH,
        TREND + "/?tab=latest",
        TREND,
    ]:
        change(path)
        body.hover()
        assert has("Save & open · @author"), path
        feed.keyboard.press("Escape")
    print("PASS public timeline navigation without page reload", flush=True)

    # Open a standalone post, then go back to a newly rendered trend card.
    change(PATH, CARD.replace('id="body"', 'id="standalone-text"'))
    feed.locator("#standalone-text").hover()
    assert has("Save & open · @author")
    feed.evaluate("history.back()")
    feed.wait_for_url("https://x.com" + TREND)
    feed.evaluate("html=>document.querySelector('main').innerHTML=html", CARD)
    assert not has("Save & open")
    feed.mouse.move(900, 510)
    body.hover()
    assert has("Save & open · @author")
    feed.locator("video").hover()
    assert not has("Save & open")
    feed.keyboard.press("Alt+x")
    assert has("Post context")
    feed.keyboard.press("Escape")
    assert call("overview")["total"] == 2
    print("PASS Back to Trending and deliberate shortcut over video", flush=True)

    other = CARD.replace(POST, "1900000000000000004")
    before = transfers()
    change(TREND, other)
    body.hover()
    assert has("Save & open")
    feed.evaluate("history.pushState({},'', '/i/messages')")
    feed.wait_for_timeout(1650)
    assert not has("Post context") and not has("Save & open")
    feed.evaluate("history.back()")
    feed.wait_for_timeout(300)
    feed.mouse.move(880, 520)
    body.hover()
    assert not has("Save & open")
    for path in [
        "/i/trending/not-a-number",
        "/i/trending/12/private",
        "/i/chat/1",
        "/i/messages",
        "/settings",
        "/compose/post",
        "/unknown/surface",
    ]:
        change(path, other)
        body.hover()
        assert not has("Save & open"), path
        feed.keyboard.press("Alt+x")
        assert not has("Post context")
        assert has("Flint is unavailable on this page")
    for invalid in [
        other.replace('data-href="/author/', 'data-href="/other/', 1),
        other.replace("<article>", '<article data-protected="true">', 1),
        other.replace("data-navigation-stop", 'data-testid="DmDrawer"'),
        other.replace(
            '<div dir="auto" lang="en">',
            '<div dir="auto" lang="en">Unrelated</div><div dir="auto" lang="en">',
        ),
        other.replace('href="/author"', 'href="/other"'),
    ]:
        change(TREND, invalid)
        body.hover()
        assert not has("Save & open"), invalid
        feed.keyboard.press("Alt+x")
        assert not has("Post context")
        assert has("Flint couldn’t verify this post")
        feed.keyboard.press("Escape")
        assert not has("Flint couldn’t verify this post")
    assert call("overview")["total"] == 2
    assert transfers() == before, transfers()
    # Ambiguity in a quote must never send even the first candidate body.
    change(
        TREND,
        other.replace(
            "The embedded post</div>",
            'The embedded post</div><div lang="en" dir="auto">Another body</div>',
        ),
    )
    feed.get_by_text("The embedded post").hover()
    feed.wait_for_timeout(670)
    assert transfers() == before, ("ambiguous quote reached preview", transfers())
    assert not has("Save & open")
    feed.keyboard.press("Alt+x")
    assert has("Flint couldn’t verify this post")
    assert transfers() == before, transfers()
    print(
        "PASS private routes, stale cards, protected and ambiguous content fail closed",
        flush=True,
    )


if __name__ == "__main__":
    main(exercise)
