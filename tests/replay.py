# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Exercise a standalone replay file without an extension, archive or network."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def exercise(browser, url, touch=False):
    errors, network = [], []
    page = browser.new_page(
        viewport={"width": 390 if touch else 1366, "height": 840},
        offline=True,
        has_touch=touch,
    )
    page.set_default_timeout(4500)
    page.on("pageerror", lambda e: errors.append(e.name))
    page.on(
        "request",
        lambda r: network.append(r.method) if r.url.startswith("http") else None,
    )
    start_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
    if not touch:
        page.clock.install(time=start_time)
    page.goto(url)
    frame = page.frames[-1]
    articles = frame.locator("article")
    first = articles.first
    first.wait_for()
    panel = frame.locator(".panel")
    assert articles.count() >= 3
    assert not frame.locator("aside, #before, #update").count()
    assert frame.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(frame.locator("#mode")).to_contain_text("Recorded Flint")
    synthetic = "Synthetic posts" in frame.locator("#mode").inner_text()
    if synthetic:
        assert not frame.locator('a[href*="x.com/"]').count()
    if touch:
        first.tap()
        frame.locator(".archive").click()
        if synthetic:
            page.locator(".prep input").first.check()
        page.locator(".backHome").click()
        page.locator(".coverage").wait_for()
        if synthetic:
            expect(page.locator(".lead .prep input").first).to_be_checked()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    else:

        def count():
            return page.evaluate(
                "async()=> (await copilotReplay.api({action:'overview'})).total"
            )

        expect(frame.locator(".mouse")).to_contain_text("Hover for 1.5 seconds")
        page.clock.pause_at(start_time + timedelta(minutes=1))
        start = count()
        cue = frame.get_by_text("Save & open", exact=False)
        first.hover()
        cue.wait_for()
        page.mouse.wheel(0, 200)
        expect(cue).to_have_count(0)
        page.clock.fast_forward(2000)
        assert count() == start and not panel.count()
        intro = frame.locator(".intro")
        frame.evaluate("scrollTo(0,0)")
        intro.hover()
        first.locator(".body").hover()
        cue.wait_for()
        intro.hover()
        page.clock.fast_forward(2000)
        assert count() == start and not panel.count()
        first.locator(".body").hover()
        cue.wait_for()
        page.clock.fast_forward(1499)
        assert count() == start and not panel.count()
        page.clock.fast_forward(1)
        assert first.get_attribute("data-inspected") is not None
        page.clock.resume()
        frame.locator(".story h2").wait_for()
        assert count() == start + 1
        expect(first.locator(".savedMark")).to_be_visible()
        choices = frame.locator(".choice")
        if choices.count() > 1:
            choices.nth(1).click()
            expect(choices.nth(1)).to_have_attribute("aria-pressed", "true")
        frame.locator(".archive").click()
        page.locator(".backHome").wait_for()
        if synthetic:
            expect(page.locator("#mode")).to_contain_text("Sample host notes")
            expect(page.locator(".prompts li")).to_have_count(2)
            expect(page.locator(".report")).to_have_count(2)
            expect(page.locator(".conversation")).to_contain_text("Counterpoints")
            expect(page.locator(".prep input")).to_have_count(2)
            page.locator(".prep input").first.check()
            page.locator(".backHome").click()
            expect(page.locator(".lead .prep input").first).to_be_checked()
            expect(page.locator(".lead .prompts")).to_contain_text("fixed one date")
            page.locator(".lead [data-action=brief]").click()
        page.locator('[data-action="add"]').first.click()
        expect(page.locator("#outlineCount")).to_contain_text("1")
        page.locator('nav [data-action="next"]').click()
        if synthetic:
            expect(page.locator(".segment .prep input").first).to_be_checked()
            expect(page.locator(".segment .prompts li")).to_have_count(2)
        page.locator('[data-action="segment"]').click()
        question = "Which result should we try to reproduce?"
        page.locator('dialog [name="question"]').fill(question)
        page.locator('dialog [type="submit"]').click()
        expect(page.locator(".segment h2")).to_have_text(question)
        page.locator('[data-action="brief"]').first.click()
        page.locator(".backHome").click()
        expect(page.locator(".coverage")).to_contain_text(str(start + 1))
        page.locator('nav [data-action="saved"]').click()
        query = page.locator("#query")
        query.fill(first.get_attribute("data-handle"))
        query.press("Enter")
        if synthetic:
            expect(page.locator("#dash")).to_contain_text("Synthetic post")
            expect(page.locator("#dash")).to_contain_text("Correction: I reran")
            expect(page.locator("#dash")).to_contain_text("I switched my coding agent")
            assert not page.locator('#dash a[href*="x.com/"]').count()
        else:
            expect(page.locator('#dash a[href*="x.com/"]').first).to_be_visible()
        page.locator('[data-action="feed"]').click()
        expect(panel).to_have_count(0)
        first.hover()
        page.keyboard.press("Alt+x")
        frame.locator(".archive").wait_for()
        page.keyboard.press("Escape")
        assert count() == start + 1
        clip = frame.locator("video").first
        if clip.count():
            clip.evaluate("v=>v.scrollIntoView({block:'center'})")
            for _ in range(24):
                if clip.evaluate("v=>v.currentTime > 0"):
                    break
                page.wait_for_timeout(100)
            assert clip.evaluate("v=>v.currentTime > 0")
            frame.locator(".pause").first.click()
            assert clip.evaluate("v=>v.paused")
        else:
            articles.nth(2).evaluate("a=>a.scrollIntoView({block:'start'})")
        articles.nth(2).focus()
        page.keyboard.press("Enter")
        y = frame.evaluate("scrollY")
        assert y > 0
        frame.locator(".archive").click()
        page.locator(".backHome").wait_for()
        page.go_back()
        expect(page.locator("#timeline")).to_be_visible()
        assert abs(frame.evaluate("scrollY") - y) < 3
        frame.locator("#latest").click()
        expect(frame.locator("#latest")).to_have_attribute("aria-pressed", "true")
        page.reload()
        page.frames[-1].locator("article").first.wait_for()
        assert count() == start
    assert not errors and not network, (errors, network)
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chromium")
        for touch in (False, True):
            exercise(browser, Path(sys.argv[1]).resolve().as_uri(), touch)
            print(
                "PASS offline",
                "touch" if touch else "mouse, keyboard, navigation and editing",
            )
