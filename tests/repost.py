# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Real extension against a synthetic Following feed. Never visit X or the user archive."""

from smoke import extension_id, main

ORIGINAL = "1900000000000000111"
REPOST = "1900000000000000222"
QUOTE = "1900000000000000333"


def repost(by="reader", extra=""):
    return f"""<div role="article" aria-labelledby="p-social p-author p-time p-text">
      <a aria-hidden="true" tabindex="-1" href="/writer/status/{ORIGINAL}"></a>
      <article role="none">
        <div id="p-social"><a href="/{by}">{by} reposted</a></div>
        <article role="none">
          <div data-post-avatar="true"></div>
          <a href="/writer"><div dir="auto">Original Writer</div></a>
          <a href="/writer/status/{ORIGINAL}" data-base-ui-tooltip-trigger id="p-time">Dec 23</a>
          <div lang="en" dir="auto"><span id="p-text"><span>Short introduction.</span></span><button>Show more</button></div>
          {extra}
        </article>
      </article>
    </div>"""


def exercise(context):
    home = context.new_page()
    home.goto(f"chrome-extension://{extension_id()}/index.html?demo=0")

    def call(action, **kw):
        return home.evaluate("r=>api(r)", dict(action=action, demo=False, **kw))

    call("setActive", active=True, automatic=False)
    feed = context.new_page()
    feed.route(
        "**/*",
        lambda route: route.fulfill(
            content_type="text/html",
            body=f'<style>main{{width:460px}}article{{padding:14px}}</style><main><div data-key="tweet-{REPOST}"></div></main>',
        ),
    )
    feed.goto("https://x.com/home")
    feed.bring_to_front()
    session = context.new_cdp_session(feed)

    def shown(label):
        feed.wait_for_timeout(160)
        return any(
            label in n.get("name", {}).get("value", "")
            for n in session.send("Accessibility.getFullAXTree")["nodes"]
        )

    def render(markup):
        feed.mouse.move(900, 600)
        feed.evaluate(
            "html=>document.querySelector('[data-key]').innerHTML=html", markup
        )
        feed.wait_for_timeout(220)

    body = feed.locator("#p-text")
    render(repost("writer"))
    body.hover()
    assert shown("Save & open · @writer"), "self-repost must trigger on its own text"
    feed.get_by_role("button", name="Show more").hover()
    assert not shown("Save & open")
    body.evaluate("e=>e.innerText+=' Expanded ending.'")
    body.hover()
    assert shown("Save & open · @writer")
    feed.wait_for_timeout(1700)
    assert shown("Post context")
    saved = call("get", id=ORIGINAL)
    assert saved["handle"] == "writer" and saved["author"] == "Original Writer"
    assert saved["body"] == "Short introduction. Expanded ending." and not call(
        "get", id=REPOST
    )
    feed.keyboard.press("Escape")
    print(
        "PASS self-repost before and after expansion saves the original only",
        flush=True,
    )

    render(repost().replace(ORIGINAL, "1900000000000000444"))
    body.hover()
    feed.keyboard.press("Alt+x")
    assert shown("Post context")
    assert call("get", id="1900000000000000444")["handle"] == "writer"
    feed.keyboard.press("Escape")

    quote = f"""<div data-slot="embedded-tweet-frame" role="link" data-href="/inner/status/{QUOTE}">
      <article><div dir="auto">Other Writer</div><span dir="ltr">@inner</span>
      <div lang="en" dir="auto">Only the quote</div></article></div>"""
    render(repost(extra=quote))
    feed.get_by_text("Only the quote").hover()
    assert shown("Save & open · @inner")
    feed.keyboard.press("Alt+x")
    assert shown("Post context") and call("get", id=QUOTE)["body"] == "Only the quote"
    feed.keyboard.press("Escape")
    print("PASS another author's repost and a quote inside a repost", flush=True)

    candidate = repost().replace(ORIGINAL, "1900000000000000555")
    for invalid in [
        candidate.replace("p-social", "other-social"),
        candidate.replace('role="none"', 'role="none" data-protected="true"', 1),
        candidate.replace('href="/writer/status/', 'href="/wrong/status/', 1),
        candidate.replace('id="p-time"', 'id="other-time"'),
        candidate.replace(
            'id="p-social"', 'id="p-social" data-testid="quoteTweet"'
        ).replace(
            '<article role="none">', '<article role="none" data-testid="quoteTweet">', 1
        ),
        candidate.replace(
            '<article role="none">', '<article role="none"><article></article>', 1
        ),
    ]:
        render(invalid)
        body.hover()
        assert not shown("Save & open"), invalid
        feed.keyboard.press("Alt+x")
        assert not shown("Post context")
    render(candidate)
    body.hover()
    assert shown("Save & open")
    # Recycle the same node for a different source, including both permalinks.
    feed.evaluate("""() => {
        for(const a of document.querySelectorAll('a[href*="/status/"]'))
            a.href='/writer/status/1900000000000000777'
        document.getElementById('p-text').innerText='Recycled post'
    }""")
    feed.wait_for_timeout(1700)
    assert not shown("Post context") and call("overview")["total"] == 3
    print("PASS ambiguous, protected, misattributed and recycled cards stay unsaved")


if __name__ == "__main__":
    main(exercise)
