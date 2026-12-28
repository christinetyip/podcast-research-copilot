# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Exercise opt-in, viewport capture and private layout exclusions without connecting to X."""

import time
from datetime import datetime, timezone

from smoke import extension_id, main


def article(pid, text="Visible example", *, attrs="", badge="", account="example"):
    stamp = datetime.now(timezone.utc).isoformat()
    return f"""<article data-testid="tweet" {attrs}>
        <div data-testid="User-Name"><a href="/{account}"><span>Test Author</span></a>
        {badge}<a href="/example/status/{pid}"><time datetime="{stamp}">now</time></a></div>
        <div data-testid="tweetText">{text}</div></article>"""


def exercise(context):
    context.set_default_timeout(5000)
    home = context.new_page()
    home.goto(f"chrome-extension://{extension_id()}/index.html?demo=0")

    def call(action, **kw):
        return home.evaluate("r=>api(r)", dict(action=action, demo=False, **kw))

    def wait_for(predicate):
        until = time.monotonic() + 7
        while time.monotonic() < until:
            if predicate():
                return
            home.wait_for_timeout(45)
        raise AssertionError("Expected archive state was not reached")

    feed = context.new_page()

    # Local synthetic responses for every document. All non-document requests abort.
    def route(request):
        if request.request.resource_type == "document":
            request.fulfill(
                content_type="text/html", body="<main>" + article("101") + "</main>"
            )
        else:
            request.abort()

    feed.route("**/*", route)
    feed.goto("https://x.com/home")
    feed.bring_to_front()

    def show(html):
        feed.evaluate("html=>document.querySelector('main').innerHTML=html", html)
        feed.wait_for_timeout(220)

    def ids():
        return {p["id"] for p in call("search", limit=100)["posts"]}

    def get(pid):
        return call("get", id=str(pid))

    show(article("101"))
    assert not ids()
    call("setActive", active=True, automatic=True)
    wait_for(lambda: get(101))
    call("setActive", active=False)
    show(article(102))
    assert not get(102)
    show("")
    call("setActive", active=True, automatic=True)
    for path in [
        "/messages/123",
        "/i/chat/55",
        "/i/messages",
        "/settings/privacy",
        "/compose/post",
        "/unknown/surface",
    ]:
        feed.evaluate("path=>history.pushState({},'',path)", path)
        show(article(103))
        assert ids() == {"101"}, path
        show("")
    feed.evaluate("history.pushState({},'','/messages/456')")
    show(article(104, "Private card still visible on a route change"))
    feed.evaluate("history.pushState({},'','/home')")
    feed.wait_for_timeout(200)
    assert not get(104)
    print("PASS opt-in, pause, private routes and unknown surfaces")

    private = [
        article(201, badge='<svg data-testid="icon-lock"></svg>'),
        article(202, attrs='aria-label="Protected account"'),
        article(203, badge='<svg aria-label="Gesloten"></svg>'),
        article(204, attrs='data-protected="true"'),
        '<section role="dialog">' + article(205) + "</section>",
        '<aside data-testid="DmDrawer">' + article(206) + "</aside>",
        article(207, attrs='style="opacity:0"'),
        article(208, attrs='aria-hidden="true"'),
        article(209, account="wrong_handle"),
        article(210, attrs='style="visibility:hidden"'),
        article(211).replace("User-Name", "Unknown"),
        article(212, attrs='data-slot="embedded-tweet-frame"'),
        article(213).replace('datetime="', 'data-no-publication="'),
        article(214).replace(
            "</article>",
            '<div data-testid="tweetText">Conflicting body</div></article>',
        ),
    ]
    show("".join(private))
    assert ids() == {"101"}, ids()
    stamp = datetime.now(timezone.utc).isoformat()
    modern = f"""<article><div data-post-avatar></div><a href="/modern"><span dir="auto">Modern</span></a>
    <a href="/modern/status/306"><time datetime="{stamp}">recent</time></a>
    <div lang="en"><div id="306-text">Modern visible text</div></div></article>"""
    show(
        modern.replace('id="306-text"', 'id="307-text"')
        .replace("/status/306", "/status/307")
        .replace(
            "</article>",
            '<div lang="en"><span id="other-text">Another body</span></div></article>',
        )
    )
    assert not get(307)
    show(
        article(
            301,
            'Public only<span role="link">quoted post</span><span hidden>secret</span>',
            badge='<svg data-testid="icon-verified"></svg>',
        )
        + modern
    )
    wait_for(lambda: get(301) and get(306))
    assert get(301)["body"] == "Public only"
    assert get(306)["body"] == "Modern visible text"
    print(
        "PASS protected, ambiguous, hidden, mismatched and embedded content. Both supported layouts captured."
    )

    show('<input type="text">' + article(401))
    wait_for(lambda: get(401))
    feed.locator("input").focus()
    feed.locator("article").hover()
    feed.keyboard.press("Alt+x")
    feed.wait_for_timeout(180)
    assert not get(401)["inspected"]
    feed.locator("input").blur()
    feed.keyboard.press("Alt+x")
    wait_for(lambda: get(401)["inspected"])
    feed.keyboard.press("Escape")
    print("PASS keyboard focus protects an editor and still permits normal inspection")

    show(
        '<div style="height:100vh"></div>'
        + article(500)
        + '<div style="height:100vh"></div>'
    )
    feed.evaluate("document.body.style.margin=0")
    feed.wait_for_timeout(130)
    assert not get(500)
    feed.evaluate("scrollBy(0,1)")
    wait_for(lambda: get(500))
    feed.evaluate("scrollTo(0,0)")
    show("".join(article(i, attrs='style="height:180px"') for i in range(600, 640)))
    for _ in range(10):
        feed.evaluate("scrollBy(0,720)")
        feed.wait_for_timeout(85)
    expected = {str(i) for i in range(600, 640)}
    wait_for(lambda: expected <= ids())
    feed.evaluate("scrollTo(0,0)")
    wait_for(lambda: get(600)["read"])
    assert not get(623)["read"]
    assert ids() == expected | {"101", "301", "306", "401", "500"}
    call("setActive", active=False)
    print(
        "PASS exact-edge entry, 40 rapid synthetic posts, deduplication and 2.5-second visibility"
    )


if __name__ == "__main__":
    main(exercise)
