# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""One known X post across views, body changes, browser history and extension reload."""

from privacy import article
from repost import ORIGINAL, repost
from smoke import extension_id, main
from timelines import CARD, PATH, POST, QUOTE, TREND

TEXT = "A browser from scratch."
LONG = TEXT + " Expanded test results."
BASE = CARD.replace("A browser from scratch.\n\nIt works with screenshots.", TEXT)
EMBED = (
    BASE.replace(POST, "1900000000000000050")
    .replace(QUOTE, POST)
    .replace("/inner/status", "/author/status")
    .replace("@inner", "@author")
    .replace("The embedded post", f'<span id="quoted">{TEXT}</span>')
)
REPOST = (
    repost()
    .replace(ORIGINAL, POST)
    .replace("/writer", "/author")
    .replace("Short introduction.", TEXT)
)
CLASSIC = article(POST, f'<span id="classic">{TEXT}</span>').replace(
    "/example", "/author"
)
# Enumerate the expected cases independently of routes.js and capture.js.
CASES = {
    "Home": ("/home", CLASSIC, "#classic"),
    "Following": ("/home?tab=following", REPOST, "#p-text"),
    "Trending": (TREND, BASE, "#body"),
    "Search": ("/search?q=browser", BASE, "#body"),
    "Profile": ("/author", BASE, "#body"),
    "Standalone": (PATH, BASE, "#body"),
    "Embedded": ("/home", EMBED, "#quoted"),
}
REQUIRED = {
    "Home",
    "Following",
    "Trending",
    "Search",
    "Profile",
    "Standalone",
    "Embedded",
}


def exercise(ctx):
    home = ctx.new_page()
    home.goto(f"chrome-extension://{extension_id()}/index.html?demo=0")

    def call(action, **kw):
        return home.evaluate("r=>api(r)", dict(action=action, demo=False, **kw))

    call("setActive", active=True, automatic=False)
    feed = ctx.new_page()
    feed.route(
        "**/*",
        lambda route: (
            route.fulfill(
                content_type="text/html", body='<main style="width:480px"></main>'
            )
            if route.request.resource_type == "document"
            else route.abort()
        ),
    )
    feed.goto("https://x.com/home")
    feed.bring_to_front()
    session = ctx.new_cdp_session(feed)
    worker = next(w for w in ctx.service_workers if extension_id() in w.url)
    worker.evaluate("""() => {
        globalThis.writes = []
        chrome.runtime.onMessage.addListener((m, s) => {
            if (s.url?.startsWith('https://x.com/') && m.action==='capture')
                writes.push([m.post.id, m.post.handle, m.post.body])
        })
    }""")

    def shown(label):
        feed.wait_for_timeout(155)
        return any(
            label in n.get("name", {}).get("value", "")
            for n in session.send("Accessibility.getFullAXTree")["nodes"]
        )

    def render(path, card, selector):
        feed.mouse.move(900, 590)
        feed.evaluate(
            """([path,card])=>{
            if(path) history.pushState({},'',path)
            document.querySelector('main').innerHTML=card
        }""",
            [path, card],
        )
        feed.wait_for_timeout(195)
        target = feed.locator(selector)
        target.hover(position={"x": 8, "y": 6})
        assert shown("Save & open · @author"), (path, selector)
        return target

    def commit(expected, *, hover=False):
        count = len(worker.evaluate("writes"))
        if hover:
            feed.wait_for_timeout(1550)
        else:
            feed.keyboard.press("Alt+x")
        assert shown("Post context")
        assert worker.evaluate("writes")[count:] == [[POST, "author", expected]]
        assert call("overview")["total"] == 1
        feed.keyboard.press("Escape")

    passed = set()
    for name, args in CASES.items():
        render(*args)
        commit(TEXT, hover=True)
        passed.add(name)
    if passed != REQUIRED:
        raise AssertionError(f"Missing layout coverage {REQUIRED - passed}")
    print("PASS same identity and one row across", sorted(passed), flush=True)

    for direction, case in [("back", "Standalone"), ("forward", "Embedded")]:
        feed.evaluate(f"history.{direction}()")
        path, card, selector = CASES[case]
        feed.wait_for_url("https://x.com" + path)
        render(None, card, selector)
        commit(TEXT)
    print("PASS Back and Forward without reload", flush=True)

    # Old timer would fire around 600 ms after the change. It must not win.
    for case in ("Trending", "Embedded"):
        target = render(*CASES[case])
        before = len(worker.evaluate("writes"))
        feed.wait_for_timeout(740)
        target.evaluate("(el,t)=>el.textContent=t", LONG)
        feed.wait_for_timeout(680)
        assert shown("Save & open · @author"), ("no fresh countdown", case)
        assert len(worker.evaluate("writes")) == before
        feed.wait_for_timeout(855)
        assert shown("Post context")
        assert worker.evaluate("writes")[before:] == [[POST, "author", LONG]]
        assert call("get", id=POST)["body"] == LONG
        feed.keyboard.press("Escape")
    render(*CASES["Home"])
    commit(TEXT)
    assert call("get", id=POST)["body"] == LONG
    print(
        "PASS single restart, updated text only, longer stored text preserved",
        flush=True,
    )
    update(ctx, feed, shown)


def update(ctx, feed, shown):
    feed.mouse.move(900, 590)
    # This profile is disposable. Only reload the isolated test extension.
    admin = ctx.new_page()
    admin.set_default_timeout(4000)
    admin.goto("chrome://extensions/")
    toggle = admin.locator("#devMode")
    if not toggle.evaluate("el=>el.checked"):
        toggle.click()
    item = admin.locator(f"extensions-item[id='{extension_id()}']")
    assert toggle.evaluate("el=>el.checked")
    with ctx.expect_event(
        "serviceworker", predicate=lambda w: extension_id() in w.url, timeout=10000
    ):
        item.locator("#dev-reload-button").click()
    feed.bring_to_front()
    feed.wait_for_timeout(1250)
    feed.locator("#classic").hover()
    assert shown("Refresh this tab"), "stale tab received no refresh guidance"
    assert not shown("Save & open")
    feed.keyboard.press("Alt+x")
    assert shown("Refresh this tab") and not shown("Post context")
    print("PASS stale tab guidance and shortcut", flush=True)
    ready = ctx.new_page()
    ready.goto(f"chrome-extension://{extension_id()}/index.html?demo=0")
    assert ready.evaluate("api({action:'overview',demo:false})")["active"]
    feed.reload()
    feed.bring_to_front()
    feed.mouse.move(900, 590)
    feed.evaluate("card=>document.querySelector('main').innerHTML=card", CLASSIC)
    feed.wait_for_timeout(850)
    feed.locator("#classic").hover(position={"x": 8, "y": 6})
    assert shown("Save & open · @author"), (
        feed.url,
        feed.evaluate("document.hasFocus()"),
        [p.url for p in ctx.pages],
    )
    feed.keyboard.press("Escape")
    print("PASS real isolated extension reload, stale tab guidance, refresh recovery")


def reconnect(ctx):
    """Interrupt startup on a synthetic Following tab, then check a concurrent pause."""
    admin = ctx.new_page()
    admin.goto(f"chrome-extension://{extension_id()}/index.html?demo=0")
    admin.evaluate("api({action:'setActive', active:true, automatic:false})")
    worker = next(w for w in ctx.service_workers if extension_id() in w.url)
    worker.evaluate("""() => {
        const original = handle;
        globalThis.attempts = 0;
        handle = async (req, sender) => {
            if (req.action !== "captureMode") return original(req, sender);
            if (++attempts === 1) throw Error("Startup interrupted");
            const mode = await original(req, sender);
            if (globalThis.delayReply)
                await new Promise(resolve => { globalThis.resumeReply = resolve; });
            return mode;
        };
    }""")
    feed = ctx.new_page()
    feed.route(
        "**/*",
        lambda route: route.fulfill(
            content_type="text/html", body=f"<main>{REPOST}</main>"
        ),
    )
    feed.goto("https://x.com/home")
    feed.bring_to_front()
    feed.wait_for_timeout(1200)
    assert worker.evaluate("attempts") == 2, "Following tab never recovered"
    feed.locator("#p-text").hover()
    feed.wait_for_timeout(1800)
    assert admin.evaluate("id=>api({action:'get',id})", POST)["handle"] == "author"

    # Hold a valid startup reply until after a newer pause reaches the tab.
    feed.mouse.move(900, 590)
    worker.evaluate("globalThis.delayReply = true")
    feed.reload()
    feed.evaluate("html=>document.querySelector('main').innerHTML=html", repost())
    feed.wait_for_timeout(150)
    assert worker.evaluate("typeof resumeReply") == "function"
    admin.evaluate("api({action:'setActive', active:false})")
    feed.wait_for_timeout(150)
    worker.evaluate("resumeReply()")
    feed.wait_for_timeout(500)
    feed.locator("#p-text").hover()
    feed.wait_for_timeout(150)
    session = ctx.new_cdp_session(feed)
    assert not any(
        "Save & open" in node.get("name", {}).get("value", "")
        for node in session.send("Accessibility.getFullAXTree")["nodes"]
    ), "Late settings reply reactivated hover"
    assert worker.evaluate("attempts") == 3, "Pause should cancel pending retries"
    assert not admin.evaluate("id=>api({action:'get',id})", ORIGINAL)
    print("PASS interrupted startup recovers on Following and respects a newer pause")


if __name__ == "__main__":
    main(exercise)
    main(reconnect)
