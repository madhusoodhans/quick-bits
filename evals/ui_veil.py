"""While an app is unfinished it is covered and cannot be used; afterwards it can. ui_veil.py out_prefix"""
import json, sys, time, urllib.request as u
from playwright.sync_api import sync_playwright
def api(p, d=None): return json.load(u.urlopen(u.Request("http://127.0.0.1:8610" + p, json.dumps(d).encode() if d else None, {"content-type": "application/json"})))
o = sys.argv[1]; ok = lambda n, c: print("ok  " if c else "FAIL", n)
with sync_playwright() as p:
    b = p.chromium.launch(); g = b.new_page(viewport={"width": 1440, "height": 900}); i = api("/api/builds", {"prompt": "A to-do list where I can tick things off and filter", "rules": []})["id"]
    g.goto(f"http://127.0.0.1:8610/?x#b={i}"); f = g.frame_locator(".screen iframe")
    def covered(name):
        g.locator(".screen .veil").wait_for(timeout=50000); g.wait_for_timeout(400); g.screenshot(path=f"{o}_{name}.png"); print("   ", " | ".join(g.locator(".veil").inner_text().split("\n")))
        r = g.evaluate("()=>{const q=document.querySelector('.screen iframe'),b=q.getBoundingClientRect(),hit=[.2,.5,.8].map(k=>document.elementFromPoint(b.x+b.width/2,b.y+b.height*k)!==q);q.focus();return [hit.every(Boolean),document.activeElement!==q]}"); ok(f"{name}: taps stay out", r[0]); ok(f"{name}: keyboard stays out", r[1])
    def free(name):      # a real mouse and keyboard: Playwright's own click misses inside a scaled frame
        g.locator(".veil").wait_for(state="detached", timeout=50000); g.wait_for_timeout(500); r = g.locator(".screen iframe").bounding_box(); k = r["width"] / 402
        x, y = f.locator("input[type=text], input:not([type])").first.evaluate("e=>{const b=e.getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2]}")
        g.mouse.click(r["x"] + x * k, r["y"] + y * k); g.keyboard.type("Milk " + name); g.keyboard.press("Enter"); g.wait_for_timeout(400); ok(f"{name}: usable", "Milk " + name in f.locator("body").inner_text())
    covered("building"); free("built")
    api(f"/api/builds/{i}/change", {"text": "Make the title say My day"}); g.get_by_role("tab", name="App").click(); covered("updating")
    if g.locator(".veil").count(): g.get_by_role("button", name="Show as a wide page").click(); g.wait_for_timeout(300); print("     wide view covered:", g.locator(".frame .veil").count() == 1); g.get_by_role("button", name="Show on an iPhone").click()
    g.get_by_role("tab", name="App").click(); free("updated"); b.close()
