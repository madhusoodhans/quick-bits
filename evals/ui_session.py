"""The session flow by hand: example, rule pop-up (bad, repeated, good), build, rule on a finished app, hide routing, new session. .venv/bin/python evals/ui_session.py out_prefix"""
import json, sys, urllib.request as u
from playwright.sync_api import sync_playwright
o = sys.argv[1]
def ok(n, c): print("ok  " if c else "FAIL", n)
with sync_playwright() as p:
    b = p.chromium.launch(); g = b.new_page(viewport={"width": 1440, "height": 900}); err = []; g.on("pageerror", lambda e: err.append(str(e)))
    shot = lambda n: g.screenshot(path=f"{o}_{n}.png")
    chips = lambda: [x.inner_text() for x in g.locator(".rmain").all()]
    def rule(t):
        g.get_by_role("button", name="Add rule").first.click(); d = g.get_by_role("dialog"); d.get_by_label("Rule").fill(t); d.get_by_role("button", name="Add rule").click()
        for _ in range(80):
            g.wait_for_timeout(100)
            if not d.count(): return None
            e = d.locator("[role=alert], [class*=error]").first
            if e.count() and e.inner_text().strip(): return e.inner_text().strip()
    g.goto("http://127.0.0.1:8610/"); g.wait_for_timeout(700); shot("new")
    ok("categories collapse", g.get_by_label("A kanban board").count() == 0 or not g.get_by_label("A kanban board").is_visible()); g.get_by_role("button", name="Hard").click(); ok("and open", g.get_by_label("A kanban board").is_visible())
    g.get_by_label("A countdown timer").click(); ok("example fills the prompt", "countdown" in g.get_by_label("Describe your app").input_value())
    for t in ("asdf", "Make it go viral", ""):
        e = rule(t); ok(f"turned away: {t!r} -> {e}", bool(e)); 
        if t == "asdf": g.wait_for_timeout(400); shot("bad")
        g.keyboard.press("Escape"); g.wait_for_timeout(300)
    ok("good rule added", rule("Must have a reset button") is None and len(chips()) == 1); e = rule("must have a reset button."); ok(f"repeat turned away: {e}", bool(e)); g.keyboard.press("Escape"); g.wait_for_timeout(300)
    g.get_by_role("button", name="Build", exact=True).click(); g.wait_for_function("() => { const s = document.querySelector(\".status\"); return s && !s.innerText.startsWith(\"Waiting\") }", timeout=45000); g.wait_for_timeout(2500); shot("live"); st = g.locator(".status").inner_text().replace("\n", " "); ok(f"status while building: {st} | tab title: {g.title()}", "Building" in st)
    def done(v):
        for _ in range(160):
            x = json.load(u.urlopen("http://127.0.0.1:8610/api/builds/" + g.url.split("#b=")[1]))
            if x["status"] not in ("queued", "running") and x["version"] >= v: return print("     ", x["status"], [(r["text"], r["status"]) for r in x["rules"]])
            g.wait_for_timeout(300)
        print("FAIL still running")
    done(1); g.wait_for_timeout(700); st = g.locator(".status").inner_text().replace("\n", " "); ok(f"status when done: {st} | tab title: {g.title()}", "Ready" in st); ok("rule came along", len(chips()) == 1)
    ok("rule on a finished app", rule("Dark background") is None); g.wait_for_timeout(500); done(1); g.wait_for_timeout(900); ok("two rules", len(chips()) == 2); shot("done")
    g.get_by_role("button", name="Show as a wide page").click(); g.wait_for_timeout(400); w = g.locator("iframe").bounding_box()["width"]; g.get_by_label("Hide routing and analysis").click(); g.wait_for_timeout(500); w2 = g.locator("iframe").bounding_box()["width"]; ok(f"app gets wider: {w:.0f} -> {w2:.0f}", w2 > w + 300); shot("wide")
    g.get_by_role("button", name="New session").click(); g.wait_for_timeout(400); ok("new session has no rules", chips() == [] and g.get_by_label("Describe your app").input_value() == "")
    ok("stays hidden after reload", (g.reload(), g.wait_for_timeout(600), g.get_by_label("Show routing and analysis").count())[2] == 1); g.get_by_label("Show routing and analysis").click(); ok("and comes back", g.locator(".flow").count() == 1)
    print("errors", err); b.close()
