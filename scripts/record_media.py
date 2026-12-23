"""Records the pictures in docs/media from the running demo, with real builds. scripts/record_media.py build|escalation|apps  (needs ffmpeg)
Waiting is played faster than it was; using the app is played at its real speed."""
import json
import subprocess
import sys
import tempfile
import time
import urllib.request as u
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
URL = "http://127.0.0.1:8610"
MEDIA = ROOT / "docs/media"


def api(path, body=None):
    return json.load(u.urlopen(u.Request(URL + path, json.dumps(body).encode() if body is not None else None, {"content-type": "application/json"}), timeout=30))


class Film:
    """Takes a screenshot whenever it is asked to, and remembers how long each one is shown."""
    def __init__(self, page):
        self.page, self.dir, self.shots = page, Path(tempfile.mkdtemp()), []

    def shot(self, show=None, speed=1):
        f = self.dir / f"{len(self.shots):05}.jpg"
        self.page.screenshot(path=f, type="jpeg", quality=100)      # png switches format with the content, and ffmpeg then starts over
        self.shots.append([f, time.time(), speed, show])

    def until(self, done, speed, limit=240):
        end = time.time() + limit
        while not done() and time.time() < end:
            self.shot(speed=speed)
            self.page.wait_for_timeout(60 * speed)

    def save(self, name, width=1000, fps=10):
        out, clock = self.dir / "out", 0.0
        out.mkdir()
        n = 0
        for i, (f, at, speed, show) in enumerate(self.shots):
            clock += show or ((self.shots[i + 1][1] - at) / speed if i + 1 < len(self.shots) else 2.5)
            while n < clock * fps:
                (out / f"{n:05}.jpg").symlink_to(f)
                n += 1
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", out / "%05d.jpg", "-vf",
                        f"scale={width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", MEDIA / name], check=True)
        print(name, round((MEDIA / name).stat().st_size / 1e6, 1), "MB,", len(self.shots), "frames")


def finished(page):
    i = page.url.split("#b=")
    return len(i) > 1 and api("/api/builds/" + i[1])["status"] not in ("queued", "running")


def build(page):
    f = Film(page)
    page.goto(URL); page.wait_for_timeout(800); f.shot(show=.8)
    page.get_by_label("Describe your app").click()
    for word in "A kanban board with drag and drop between columns".split(" "):
        page.keyboard.type(word + " "); f.shot(show=.13)
    page.get_by_role("button", name="Build", exact=True).click()
    f.until(lambda: finished(page), 4)
    page.wait_for_timeout(700); f.shot(show=1.2)
    frame = page.frame_locator(".screen iframe"); box = page.locator(".screen iframe").bounding_box(); k = box["width"] / 402
    def middle(e):
        r = e.evaluate("e => { const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2] }"); return box["x"] + r[0] * k, box["y"] + r[1] * k
    grips = [frame.locator(s) for s in ("[class*=grip]", "[class*=handle]", "[class*=drag]", "[class*=card]")]
    grip = next(g for g in grips if g.count()).first
    x, y = middle(grip); page.mouse.move(x, y); page.mouse.down()
    names = [c.strip().split("\n")[0] for c in frame.locator("[class*=card]").all_inner_texts() if c.strip()]
    goal = frame.get_by_text(names[-1], exact=True).first        # a card in the last column
    before = frame.locator("body").inner_text()
    for n in range(1, 16):
        gx, gy = middle(goal)       # the board may close the gap while the card is carried
        page.mouse.move(x, y + (gy - y) * n / 15); f.shot(show=.09)
    page.mouse.up(); page.wait_for_timeout(300); f.shot(show=2.5); f.save("build.gif"); print("the card moved:", frame.locator("body").inner_text() != before)


def escalation(page):
    b = api("/api/builds", {"prompt": "A unit converter for length, weight and temperature", "rules": []})["id"]
    def run(text=None):
        if text: api(f"/api/builds/{b}/change", {"text": text})
        while api("/api/builds/" + b)["status"] in ("queued", "running"): time.sleep(.5)
    run(); run("Add iphone style tab toggles")
    page.goto(f"{URL}/#b={b}"); page.wait_for_timeout(1500); f = Film(page); f.shot(show=1.2)
    field = page.get_by_label("Ask for a change"); field.click()
    for word in "No, the tabs still dont look like iPhone tabs".split(" "):
        page.keyboard.type(word + " "); f.shot(show=.15)
    page.get_by_role("button", name="Change", exact=True).click(); page.wait_for_timeout(300)
    f.until(lambda: finished(page), 5); page.wait_for_timeout(700); f.shot(show=3); f.save("escalation.gif")


def apps(page):
    ids = json.loads((ROOT / "results/suite_ids.json").read_text()); cells = []
    import base64
    for i in ids:
        b = api("/api/builds/" + i)
        if b["status"] != "done": continue
        p = page.context.browser.new_page(viewport={"width": 402, "height": 812}, device_scale_factor=1)
        p.goto(f"{URL}/apps/{i}/{b['version']}/?device=iphone"); p.wait_for_timeout(400); cells.append(base64.b64encode(p.screenshot()).decode()); p.close()
    page.set_viewport_size({"width": 1400, "height": 560})
    page.set_content("<body style='margin:0;padding:24px;box-sizing:border-box;display:grid;grid-template-columns:repeat(6,1fr);gap:20px;background:#eceef1'>" +
                     "".join(f"<img style='width:100%;border-radius:22px;outline:5px solid #111' src='data:image/png;base64,{c}'>" for c in cells[:12]))
    page.wait_for_timeout(300); page.screenshot(path=MEDIA / "apps.png", full_page=True); print("apps.png", len(cells), "apps")


if __name__ == "__main__":
    MEDIA.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        pg = browser.new_context(viewport={"width": 1360, "height": 850}, color_scheme="light").new_page()
        {"build": build, "escalation": escalation, "apps": apps}[sys.argv[1]](pg)
        browser.close()
