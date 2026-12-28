# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Exercise a virtualized Home feed in a disposable profile with no real X traffic."""

from privacy import article
from smoke import extension_id, main


def exercise(context):
    home = context.new_page()
    home.goto(f"chrome-extension://{extension_id()}/index.html?demo=0")

    def call(action, **kw):
        return home.evaluate("r=>api(r)", dict(action=action, demo=False, **kw))

    call("setActive", active=True, automatic=False)
    feed = context.new_page()
    feed.route(
        "**/*",
        lambda route: (
            route.fulfill(
                content_type="text/html",
                body="<style>article{width:440px;height:220px;padding:24px}main{height:5000px}</style><main>"
                + article(701)
                + "</main>",
            )
            if route.request.resource_type == "document"
            else route.abort()
        ),
    )
    feed.goto("https://x.com/home")
    feed.bring_to_front()
    feed.wait_for_timeout(350)
    cdp = context.new_cdp_session(feed)

    def shown(label):
        feed.wait_for_timeout(130)
        return any(
            label in n.get("name", {}).get("value", "")
            for n in cdp.send("Accessibility.getFullAXTree")["nodes"]
        )

    def move():
        feed.mouse.move(110, 63)
        return shown("Save & open")

    assert move()
    feed.evaluate("scrollBy(0, 1000)")
    assert not shown("Save & open")
    feed.evaluate(
        """html=>{
        const main=document.querySelector("main");
        main.style.paddingTop="1000px";
        main.innerHTML=html;
    }""",
        article(702),
    )
    feed.wait_for_timeout(1650)
    assert not shown("Save & open") and not call("overview")["total"]
    feed.mouse.move(112, 63)
    assert shown("Save & open")
    feed.mouse.move(920, 580)
    print(
        "PASS scroll cancels, replacement under stationary pointer stays unsaved",
        flush=True,
    )

    def replace(html, body=False):
        feed.mouse.move(920, 580)
        feed.evaluate(
            """([html,body])=>{
            if(body) document.body.replaceWith(document.createElement('body'));
            document.body.innerHTML='<main style="padding-top:1000px">'+html+'</main>';
            scrollTo(0, 1000);
        }""",
            [html, body],
        )
        feed.wait_for_timeout(250)
        assert feed.evaluate(
            "document.elementFromPoint(110,63).closest('article') !== null"
        )

    # X places a full-size link over an inert photo. Use synthetic identities.
    media = """<div style="position:relative;width:400px;height:130px">
      <div inert><div data-slot="xds-context-menu-trigger"><img alt="Photo" width="400" height="130"></div></div>
      <a style="position:absolute;inset:0" href="/_author_/status/2137124383500177791/photo/1"><span>View media</span></a>
      </div>"""
    modern = (
        """<article role="none"><div data-post-avatar></div>
      <a href="/_author_"><div dir="auto">Test Author</div></a>
      <a href="/_author_/status/2137124383500177791" id="post-time">now</a>
      <div dir="auto" lang="en"><span id="post-text">A short post</span></div>"""
        + media
        + "</article>"
    )
    replace(modern)
    photo = feed.locator('a[href*="/photo/"]')
    photo.hover()
    assert shown("Save & open"), "The photo overlay swallowed the hover"
    feed.mouse.down()
    feed.mouse.move(900, 600)
    feed.mouse.up()
    assert not shown("Save & open")
    photo.hover()
    assert shown("Save & open")
    photo.evaluate("a=>a.href='/_author_/status/987/photo/1'")
    feed.wait_for_timeout(1600)
    assert not shown("Post context") and not call("overview")["total"]
    for path in [
        "/_author_",
        "/_author_/status/987/photo/1",
        "https://example.org/_author_/status/2137124383500177791/photo/1",
    ]:
        replace(modern.replace("/_author_/status/2137124383500177791/photo/1", path))
        feed.locator("article div[style] a").hover()
        assert not shown("Save & open")
    replace(modern)
    photo.hover()
    feed.wait_for_timeout(1700)
    assert shown("Post context")
    assert call("get", id="2137124383500177791")["body"] == "A short post"
    feed.keyboard.press("Escape")
    print(
        "PASS post photo hover, click cancellation, changed links and unrelated links",
        flush=True,
    )

    linked = article(703).replace("<a href=", '<a role="link" href=')
    replace(linked)
    timestamp = move()
    print("Timestamp marked as link:", timestamp, flush=True)
    replace(article(704), body=True)
    remounted = move()
    print("Feed remounted:", remounted, flush=True)
    assert timestamp and remounted
    feed.wait_for_timeout(1650)
    assert shown("Post context") and call("get", id="704")["kept"]
    feed.keyboard.press("Escape")
    assert call("overview")["total"] == 2
    replace(article(705, attrs='data-protected="true"'))
    assert not move()
    feed.keyboard.press("Alt+x")
    assert not shown("Post context") and not call("get", id="705")
    replace(article(706))
    feed.mouse.move(110, 63)
    feed.keyboard.press("Alt+x")
    assert shown("Post context") and call("get", id="706")["kept"]
    print("PASS protected post skipped, shortcut works after feed replacement")


if __name__ == "__main__":
    main(exercise)
