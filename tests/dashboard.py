# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Exercise the full dashboard in a disposable profile with synthetic data."""

import os
from pathlib import Path

from playwright.sync_api import expect
from smoke import extension_id, main


def exercise(context):
    base = f"chrome-extension://{extension_id()}/index.html"
    tab = context.new_page()
    errors = []
    tab.on("pageerror", lambda exc: errors.append(str(exc)))
    context.set_default_timeout(5000)
    tab.set_viewport_size({"width": 1366, "height": 800})
    tab.goto(base + "?demo=1")
    loc = tab.locator

    def click(action, where=""):
        loc(f'{where} [data-action="{action}"]').first.click()

    def photo(name):
        tab.evaluate("()=>document.fonts.ready")
        assert tab.evaluate("()=>document.documentElement.scrollWidth <= innerWidth")
        if folder := os.getenv("DASHBOARD_SHOTS"):
            expect(loc("#toast")).not_to_be_visible()
            tab.screenshot(path=str(Path(folder) / (name + ".png")), full_page=True)

    def form(text=None):
        if text is not None:
            loc("dialog textarea").first.fill(text)
        loc("dialog [type=submit]").click()
        expect(loc("dialog")).not_to_be_visible()

    try:
        expect(loc(".lead h2")).to_contain_text("rewrite")
        expect(loc("#mode")).to_contain_text("Authored")
        expect(loc(".coverage")).to_contain_text("7 sample posts")
        expect(loc(".coverage")).not_to_contain_text("analyzed")
        photo("ideas")
        # Render a large overview locally, without populating the archive or calling Flint.
        tab.evaluate("""() => {
            const original = data;
            const lead = data.pitches[0];
            data = {...data,pitches:Array.from({length:200},(_,i)=>({...lead,
                id:String(i+1), authors:16, count:25,
                question:'<script>Untrusted</script> '+lead.question
            }))};
            dash.innerHTML = ideas();
            data = original;
        }""")
        expect(loc(".idea")).to_have_count(6)
        expect(loc(".lead .extra")).to_have_text("+12")
        expect(loc("#dash script")).to_have_count(0)
        expect(loc("[data-action=expand]")).to_contain_text("200")
        click("refresh")
        expect(loc(".idea")).to_have_count(2)
        tab.set_viewport_size({"width": 390, "height": 800})
        photo("narrow")
        tab.set_viewport_size({"width": 1366, "height": 800})
        tab.get_by_role("button", name="Intent", exact=True).click()
        expect(loc(".empty")).to_be_visible()
        tab.get_by_role("button", name="All", exact=True).click()
        click("people")
        expect(loc("dialog .report")).to_have_count(4)
        tab.keyboard.press("Escape")
        click("add", ".lead")
        expect(loc("#outlineCount")).to_have_text("1")
        click("add", ".idea")
        expect(loc("#outlineCount")).to_have_text("2")
        click("brief", ".lead")
        expect(loc("h1")).to_have_text("Recording brief")
        assert "pitch=1001" in tab.url
        photo("brief")
        click("ask")
        expect(loc("select[name=scope]")).to_have_value("here")
        expect(loc("select[name=scope] option").first).to_contain_text("rewrite")
        loc("dialog textarea").fill("What did they test in Rust?")
        loc("#submitAsk").click()
        expect(loc("#saveControls")).to_be_visible()
        expect(loc("#submitAsk")).not_to_be_visible()
        click("saveAnswer")
        expect(loc(".pastAnswer")).to_have_count(1)
        tab.keyboard.press("Escape")
        click("next", "nav")
        first = "#segment-1001"
        expect(loc(".segment")).to_have_count(2)
        click("notes", first)
        form("Bring the parser timings.")
        expect(loc(first + " .annotation")).to_have_text("Bring the parser timings.")
        click("segment", first)
        form("What does a faster build buy us?")
        expect(loc(first + " h2")).to_have_text("What does a faster build buy us?")
        photo("outline")
        click("down", first)
        expect(loc(".segment").last).to_have_id("segment-1001")
        expect(loc("[data-action=simulation]")).to_have_count(0)
        # Drive new evidence through the isolated host, with no simulation UI.
        tab.evaluate("()=>api({demo:true,action:'seed',id:'1006'})")
        click("refresh")
        expect(loc(first + " [data-action=ack]")).to_be_visible()
        expect(loc(first + " .conversation ol")).not_to_contain_text(
            "3-second improvement"
        )
        expect(loc(first + " .conversation")).to_contain_text("cold-cache")
        expect(loc(first + " .report").last).to_contain_text("later correction")
        photo("correction")
        expect(loc(first + " h2")).to_have_text("What does a faster build buy us?")
        expect(loc(first + " .annotation")).to_have_text("Bring the parser timings.")
        click("ack", first)
        expect(loc(first + " [data-action=ack]")).not_to_be_visible()
        click("removeSegment", first)
        form()
        expect(loc(".segment")).to_have_count(1)
        click("home", "nav")
        expect(loc(".coverage")).to_contain_text("8 sample posts")
        click("brief", ".lead")
        click("edit")
        long_question = "What would make a rewrite worth our time if the baseline changed after the first experiment, and how should we account for the difference between warm and cold caches?"
        form(long_question)
        expect(loc(".lead h2")).to_have_text(long_question)
        tab.set_viewport_size({"width": 1024, "height": 768})
        photo("long")
        click("dismiss")
        form()
        loc("details[data-key=dismissed] summary").click()
        click("restore")
        expect(loc(".lead h2")).to_have_text(long_question)
        click("brief", ".lead")
        click("merge")
        loc("dialog [name=target]").select_option(index=1)
        form()
        expect(loc(".lead h2")).not_to_have_text(long_question)
        tab.set_viewport_size({"width": 1366, "height": 800})
        click("saved", "nav")
        expect(loc(".entry")).to_have_count(8)
        tab.keyboard.press("/")
        expect(loc("#query")).to_be_focused()
        tab.keyboard.press("Escape")
        photo("saved")
        click("menu", "article[data-id='3001']")
        click("toolEdit")
        loc("dialog [name=tool0]").fill("Test tool alias")
        form()
        loc("article[data-id='3001'] summary").first.click()
        expect(loc("article[data-id='3001']")).to_contain_text("Test tool alias")
        click("menu", "article[data-id='1005']")
        click("note")
        form("Check the comparison.")
        expect(loc("article[data-id='1005'] .annotation")).to_contain_text("Check")
        loc("#query").fill("Rust")
        loc("#query").press("Enter")
        expect(loc("article[data-id='5001']")).not_to_be_visible()
        click("saved", "nav")
        expect(loc(".entry")).to_have_count(8)
        loc("#selectPage").check()
        click("deleteSelection")
        form()
        expect(loc(".entry")).to_have_count(0)
        click("history")
        expect(loc(".pastAnswer .missing")).to_be_visible()
        tab.keyboard.press("Escape")
        tab.goto(base + "?demo=0")
        expect(loc(".welcome")).to_be_visible()
        photo("welcome")
        click("settings", ".welcome")
        expect(loc("dialog input[name=active]")).not_to_be_checked()
        tab.keyboard.press("Escape")
        # Inject a disconnect in this isolated extension page, then restore its transport.
        tab.evaluate("""async () => {
            const send = api;
            try {
                api = async () => { throw Error('Disconnected'); };
                await refresh();
            } finally { api = send; }
        }""")
        expect(loc(".empty")).to_contain_text("Cannot load")
        click("refresh", "#dash")
        expect(loc(".welcome")).to_be_visible()
        assert not errors, errors
    except Exception:
        print(tab.locator("body").inner_text()[:1000], errors)
        raise
    print(
        "PASS ranked pitches → evidence → scoped Ask → outline edits, order, update, deletion and saved-answer warning"
    )


if __name__ == "__main__":
    main(exercise)
