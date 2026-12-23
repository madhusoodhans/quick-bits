"""Screenshots of the suite's apps in one sheet: .venv/bin/python evals/shots.py out.png"""
import asyncio, json, sys, urllib.request as u
from playwright.async_api import async_playwright
ids = json.load(open("results/suite_ids.json"))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); cells = []
        for i in ids:
            j = json.load(u.urlopen(f"http://127.0.0.1:8610/api/builds/{i}"))
            if not j["version"]: continue
            pg = await b.new_page(viewport={"width": 402, "height": 812}); await pg.goto(f"http://127.0.0.1:8610/apps/{i}/{j['version']}/?device=iphone"); await pg.wait_for_timeout(300)
            import base64; cells.append((j["title"], base64.b64encode(await pg.screenshot()).decode())); await pg.close()
        s = await b.new_page(viewport={"width": 1640, "height": 1000})
        await s.set_content("<body style='margin:8px;display:grid;grid-template-columns:repeat(8,1fr);gap:8px;font:14px sans-serif;background:#999'>" + "".join(f"<div>{t}<img style='width:100%' src='data:image/png;base64,{x}'></div>" for t, x in cells))
        await s.screenshot(path=sys.argv[1], full_page=True); await b.close()
asyncio.run(main())
