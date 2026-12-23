"""Runs a generated app in a headless browser and reports only what was measured: errors, colours, sizes, text, controls.

The app is model-written code, so each check gets a fresh context, all network requests are refused, the page carries the
same content policy as the preview, and everything has a time limit."""
import asyncio
import colorsys
import re
from html import escape

from playwright.async_api import async_playwright

CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; "
       "media-src data: blob:; form-action 'none'; base-uri 'none'; sandbox allow-scripts allow-forms allow-modals")

# An iPhone 17 Pro is 402 x 874 points. The status bar takes the top 62, and the home indicator lies over the bottom 34.
SCREEN = {"width": 402, "height": 812}
PHONE = "<style>:root{--safe-bottom:34px !important}::-webkit-scrollbar{display:none}*,::before,::after{backdrop-filter:none !important;-webkit-backdrop-filter:none !important}</style>"       # frosted bars leak past the phone's round corners and make text coarser
# Only in the preview: tells the phone frame which colour is behind the status bar.
REPORT = """<script>(()=>{let was;const seen=()=>{let e=document.elementFromPoint(innerWidth/2,1)||document.body,c;for(;e;e=e.parentElement){c=getComputedStyle(e).backgroundColor;
const a=c.match(/[,/] *([.0-9]+%?)\\)$/);if(c!=="transparent"&&!(/rgba|\\//.test(c)&&a&&parseFloat(a[1])<.9))break}c=e?c:"white";if(c!==was)parent.postMessage({screen:was=c},"*")};addEventListener("load",seen);setInterval(seen,300)})()</script>"""

SCAN = r"""() => {
  const vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0.05 };
  const cv = document.createElement('canvas'); cv.width = cv.height = 1; const cx = cv.getContext('2d', {willReadFrequently: true});
  const rgba = c => { cx.clearRect(0,0,1,1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0,0,1,1); return [...cx.getImageData(0,0,1,1).data] };
  const colors = {}; const add = (c, where) => { if (!c || c === 'none' || c === 'transparent') return; const v = rgba(c); if (v[3] < 25) return; const k = v.slice(0,3).join(','); (colors[k] = colors[k] || {n: 0, where: new Set()}).n++; colors[k].where.add(where) };
  const find = s => (s || '').match(/(rgba?|hsla?|oklch|oklab|lab|lch|color)\([^()]*\)|#[0-9a-f]{3,8}\b/gi) || [];
  const all = [...document.querySelectorAll('html, body, body *')].filter(e => !['SCRIPT','STYLE'].includes(e.tagName) && vis(e));
  for (const e of all) { const s = getComputedStyle(e), t = e.tagName.toLowerCase();
    add(s.backgroundColor, t + ' background'); for (const c of find(s.backgroundImage)) add(c, t + ' gradient');
    if ([...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) add(s.color, t + ' text');
    if (parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none') add(s.borderTopColor, t + ' border');
    for (const c of find(s.boxShadow)) add(c, t + ' shadow');
    if (e instanceof SVGElement) { add(s.fill, t + ' fill'); add(s.stroke, t + ' line') }
    if (t === 'canvas') try { const d = e.getContext('2d').getImageData(0,0,e.width,e.height).data; const seen = {}; const st = Math.max(4, Math.floor(d.length/4/3000)*4); for (let i=0;i<d.length;i+=st) if (d[i+3]>200) { const k=[d[i],d[i+1],d[i+2]].map(x=>x>>4<<4).join(','); seen[k]=(seen[k]||0)+1 } Object.entries(seen).filter(x=>x[1]>8).forEach(x=>add('rgb('+x[0]+')','canvas drawing')) } catch {} }
  const label = e => (e.innerText || e.value || e.getAttribute('aria-label') || e.title || e.placeholder || '').trim().replace(/\s+/g,' ').slice(0,60);
  const box = e => { const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)] };
  const btn = all.filter(e => e.matches('button, [role=button], input[type=button], input[type=submit], input[type=reset], a[href]'));
  const field = all.filter(e => e.matches('input:not([type=button]):not([type=submit]):not([type=reset]), select, textarea'));
  const fl = e => (e.labels && e.labels[0] && e.labels[0].innerText.trim()) || label(e) || e.name || e.id;
  return { colors: Object.entries(colors).map(([k, v]) => ({rgb: k.split(',').map(Number), n: v.n, where: [...v.where].slice(0, 4)})),
    text: document.body.innerText.trim().slice(0, 4000), title: document.title,
    buttons: btn.map(e => ({label: label(e), size: box(e)})).slice(0, 60),
    fields: field.map(e => ({label: fl(e), type: e.type || e.tagName.toLowerCase(), size: box(e)})).slice(0, 40),
    out: [...btn, ...field].filter(e => { if (e.getBoundingClientRect().right <= innerWidth + 1) return false; for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) if (getComputedStyle(p).overflowX !== 'visible') return false; return true }).map(label).slice(0, 4),
    fontMin: Math.min(...all.filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())).map(e => parseFloat(getComputedStyle(e).fontSize)), 99),
    overflow: document.documentElement.scrollWidth - innerWidth, wide: all.filter(e => e.getBoundingClientRect().right > innerWidth + 1).slice(-3).map(e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : typeof e.className === 'string' && e.className ? '.' + e.className.split(' ')[0] : '')), elements: all.length };
}"""


STATE = r"""() => {
  const vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0.05 };
  const f = [...document.querySelectorAll('input, select, textarea')].filter(vis).slice(0, 30).map(e => {
    const n = ((e.labels && e.labels[0] && e.labels[0].innerText) || e.getAttribute('aria-label') || e.placeholder || e.name || e.id || e.type).trim().replace(/\s+/g, ' ').slice(0, 40);
    const v = e.type === 'checkbox' || e.type === 'radio' ? (e.checked ? 'ticked' : 'not ticked') : e.tagName === 'SELECT' ? (e.selectedOptions[0] || {}).text : e.value;
    return n + ' = ' + (v || 'empty') });
  const struck = [...document.querySelectorAll('body *')].filter(e => vis(e) && !e.children.length && e.innerText && getComputedStyle(e).textDecorationLine.includes('line-through')).slice(0, 5).map(e => e.innerText.trim());
  return document.body.innerText.trim().slice(0, 1500) + (f.length ? '\nFields: ' + f.join('; ') : '') + (struck.length ? '\nCrossed out: ' + struck.join('; ') : '');
}"""


def iphone(files, title, colour):
    """The tags that let an app run full screen from the iPhone's Home Screen. Added here, so no model has to remember them."""
    html = re.sub(r"[ \t]*<meta[^>]*name=[\"'](viewport|theme-color|(apple-)?mobile-web-app-[a-z-]+)[\"'][^>]*>\n?", "", files.get("index.html", ""), flags=re.I)
    tags = "\n".join(f'  <meta name="{n}" content="{escape(c, quote=True)}">' for n, c in (
        ("viewport", "width=device-width, initial-scale=1, viewport-fit=cover"), ("theme-color", colour), ("mobile-web-app-capable", "yes"), ("apple-mobile-web-app-capable", "yes"),
        ("apple-mobile-web-app-status-bar-style", "default"), ("apple-mobile-web-app-title", title)))
    return {**files, "index.html": re.sub(r"<head[^>]*>", lambda m: m[0] + "\n" + tags, html, count=1, flags=re.I)}


def inline(files, phone=False, report=False):
    """One self-contained page out of the three files. phone: with the room an iPhone keeps free for its home indicator."""
    html = files.get("index.html", "")
    css = files.get("styles.css", "").replace("</style", "<\\/style")
    js = files.get("app.js", "").replace("</script", "<\\/script")
    html = re.sub(r"<link[^>]*styles\.css[^>]*>", "", html, flags=re.I)
    html = re.sub(r"<script[^>]*app\.js[^>]*>\s*</script>", "", html, flags=re.I)
    style, script = f"<style>\n{css}\n</style>" + (PHONE if phone else "") + (REPORT if report else ""), f"<script>\n{js}\n</script>"
    html = re.sub(r"</head>", lambda m: style + "\n</head>", html, count=1, flags=re.I) if re.search(r"</head>", html, re.I) else style + html
    k = html.lower().rfind("</body>")
    return html[:k] + script + "\n" + html[k:] if k >= 0 else html + script


def colour_name(rgb):
    r, g, b = (x / 255 for x in rgb)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    h *= 360
    chroma = max(r, g, b) - min(r, g, b)
    if chroma < 0.035 or (s < 0.12 and chroma < 0.1):
        return "white" if l > 0.96 else "black" if l < 0.07 else "very light grey" if l > 0.88 else "dark grey" if l < 0.35 else "grey"
    hue = next(n for lim, n in ((14, "red"), (42, "orange"), (68, "yellow"), (160, "green"), (190, "teal"), (252, "blue"), (290, "purple"), (335, "pink"), (361, "red")) if h < lim)
    if hue == "orange" and l < 0.4:
        hue = "brown"
    tone = "very pale " if l > 0.93 else "light " if l > 0.75 else "very dark " if l < 0.16 else "dark " if l < 0.33 else ""
    return tone + hue


STUCK = ": it is on the page, but "


class Browser:
    async def start(self):
        self.pw = await async_playwright().start()
        self.b = await self.pw.chromium.launch(args=["--disable-gpu"])

    async def stop(self):
        await self.b.close()
        await self.pw.stop()

    async def open(self, files, clock=False):
        """A page with the app loaded. Returns (context, page, errors)."""
        ctx = await self.b.new_context(viewport=SCREEN, has_touch=True, service_workers="block")
        ctx.set_default_timeout(3000)
        errors = []
        body = inline(files, phone=True)

        async def serve(route):
            if route.request.url == "http://app.test/":
                await route.fulfill(status=200, content_type="text/html; charset=utf-8", headers={"content-security-policy": CSP}, body=body)
            else:
                errors.append(f"Tried to load {route.request.url[:80]} from the network")
                await route.abort()
        await ctx.route("**/*", serve)
        page = await ctx.new_page()
        if clock:       # the page's own clock stands still between steps: waits are exact and take no real time
            await page.clock.install()
        page.on("pageerror", lambda e: errors.append(str(e)[:300]))
        page.on("console", lambda m: errors.append(m.text[:300]) if m.type == "error" else None)
        page.on("dialog", lambda d: asyncio.ensure_future(d.accept("test")))
        await page.goto("http://app.test/", wait_until="load", timeout=8000)
        await page.wait_for_timeout(350)
        return ctx, page, errors

    async def look(self, files):
        """What is on the finished page. Raises nothing: a page that hangs is reported as an error."""
        async def run():
            ctx, page, errors = await self.open(files)
            try:
                s = await page.evaluate(SCAN)
            finally:
                await ctx.close()
            return {**s, "errors": list(dict.fromkeys(errors))}
        try:
            return await asyncio.wait_for(run(), 20)
        except Exception as e:
            return {"errors": [f"The page did not finish loading ({type(e).__name__})"], "colors": [], "text": "", "title": "", "buttons": [], "fields": [], "fontMin": 0, "overflow": 0, "elements": 0}

    async def _stuck(self, page, target):
        """Why a control could not be used, and what a person could use instead. Starts with STUCK if the control is there."""
        try:
            at = page.locator(target).first
            if not await at.count():
                return ": there is no such element"
            why = "it is hidden" if not await at.is_visible() else "it is switched off" if not await at.is_enabled() else "something covers it"
            s = await page.evaluate(SCAN)
            return f"{STUCK}{why}. A person can only use these now: buttons " + (", ".join(b["label"] or "unnamed" for b in s["buttons"][:20]) or "none") + "; fields " + (", ".join(f["label"] for f in s["fields"][:20]) or "none")
        except Exception:
            return ""

    async def try_out(self, files, steps):
        """Plays steps [{do, target, value}] like a person would. Returns (transcript, errors, problem or None)."""
        async def run():
            ctx, page, errors = await self.open(files, clock=True)
            log = []
            try:
                await page.clock.run_for(100)
                before = await page.evaluate(STATE)
                log.append("On opening, the page shows: " + squash(before))
                for s in map(tidy, steps[:24]):
                    try:
                        await self._do(page, s)
                    except Exception:
                        return log, errors, f"could not {s.get('do')} \"{s.get('target')}\"" + await self._stuck(page, s.get("target"))
                    if s["do"] == "wait":
                        await page.clock.run_for(min(int(s["value"]) if s["value"].isdigit() else 1000, 120000))
                    else:
                        await page.clock.run_for(100)       # lets short delays and re-drawing happen
                    now = await page.evaluate(STATE)
                    what = f"{s['do']} \"{s.get('target') or ''}\"" + (f" with \"{s['value']}\"" if s.get("value") else "")
                    log.append(f"After {what}: " + (difference(before, now)))
                    before = now
                if steps:
                    log.append("At the end, the page shows: " + squash(before))
                return log, errors, None
            finally:
                await ctx.close()
        try:
            return await asyncio.wait_for(run(), 40)
        except Exception as e:
            return [], [], f"the test did not finish ({type(e).__name__})"

    async def _drag(self, page, loc, to, looks):
        """Step by step like a finger, so that pointer events and drag events both see it. looks: how often to look where the target is now."""
        await loc.scroll_into_view_if_needed()
        await loc.hover()
        await page.mouse.down()
        await page.clock.run_for(600)       # some apps start a drag after a long press
        await to.scroll_into_view_if_needed()
        at = None
        for _ in range(looks):
            b = await to.bounding_box()
            if not b or at and b["x"] < at[0] < b["x"] + b["width"] and b["y"] < at[1] < b["y"] + b["height"]:
                break
            at = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
            await page.mouse.move(*at, steps=10)
            if looks > 1:
                await page.clock.run_for(50)
        await page.mouse.up()

    async def _do(self, page, s):
        do, t, v = s.get("do"), s.get("target") or "", str(s.get("value") or "")
        if do == "wait":
            return
        if do == "press":
            return await page.keyboard.press(v or t)
        loc = page.locator(t).first
        if do == "click":
            await loc.click()
        elif do == "type":
            await loc.fill(v)
        elif do == "choose":
            try:
                await loc.select_option(label=v)
            except Exception:
                await loc.select_option(value=v)
        elif do == "drag":
            before = await page.evaluate(STATE)
            await self._drag(page, loc, page.locator(v).first, 1)
            await page.clock.run_for(100)
            if await page.evaluate(STATE) == before:        # the page may move the target when the item is lifted: once more, following it as a person does
                await self._drag(page, loc, page.locator(v).first, 4)
        else:
            raise ValueError(do)


def squash(t):
    return re.sub(r"\s*\n\s*", " | ", t.strip())[:1300]


def difference(a, b):
    """What an action changed on the page, line by line."""
    x, y = a.split("\n"), b.split("\n")
    x = [f for l in x for f in (l[8:].split("; ") if l.startswith("Fields: ") else [l])]
    y = [f for l in y for f in (l[8:].split("; ") if l.startswith("Fields: ") else [l])]
    new = [l.strip() for l in y if l.strip() and l not in x]
    gone = [l.strip() for l in x if l.strip() and l not in y]
    if not new and not gone:
        return "nothing on the page changed" if a == b else "the same items are shown in another order or number"
    return "; ".join(p for p in ("now shows: " + " | ".join(new)[:500] if new else "", "no longer shows: " + " | ".join(gone)[:300] if gone else "") if p)


def tidy(step):
    """The tester sometimes runs a value into the JSON around it: ":8", "}, {"."""
    cut = lambda v: re.split(r"[\"']?\s*\}\s*[,\]]", str(v))[0].strip() if v is not None else ""
    v = cut(step.get("value"))
    return {"do": step["do"], "target": cut(step.get("target")), "value": v[1:] if re.match(r":\d", v) else v}
