"""Plays every recorded drag test again with the current browser code. No model is used. drag_eval.py [how many=24]"""
import asyncio, json, sys
from pathlib import Path
sys.path.insert(0, ".")
from engine.browser import Browser
rows = {}
for l in open("data/tests.jsonl"):
    r = json.loads(l)
    if any(s["do"] == "drag" for s in r["steps"]): rows[r["build"], r["version"], r["text"]] = r
async def main():
    b, lim = Browser(), asyncio.Semaphore(4); await b.start()
    async def one(r):
        d = Path(f"data/builds/{r['build']}/v{r['version']}")
        if not d.exists(): return
        async with lim: log, err, stuck = await b.try_out({p.name: p.read_text() for p in d.iterdir()}, r["steps"])
        nothing = lambda ls: any(l.startswith("After drag") and "nothing on the page changed" in l for l in ls)
        return r["build"], r["version"], "before: " + ("no effect" if nothing(r["log"]) else "moved"), "now: " + ("STUCK " + stuck[:60] if stuck else "no effect" if nothing(log) else "moved"), r["text"][:70]
    out = [x for x in await asyncio.gather(*(one(r) for r in list(rows.values())[-int(sys.argv[1] if len(sys.argv) > 1 else 24):])) if x]
    print(*out, sep="\n"); await b.stop()
asyncio.run(main())
