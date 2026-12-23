"""Glimmer on its own: how long it thinks per level and how fast it writes. glimmer_probe.py [url] [model]"""
import asyncio, json, sys, time
import httpx
URL, M = (sys.argv + ["http://127.0.0.1:8611", "muse-glimmer-1.5-30b"][len(sys.argv) - 1:])[1:3]
BUG = "This app code has a bug: `let total=0; items.forEach(i=>total+i.price); show(total)`. Say what is wrong in one sentence, then give the corrected line."
PAGE = "Write a complete single-file HTML tip calculator for an iPhone: amount, tip percent buttons, number of people, total per person. Only the code."
async def one(c, name, text, effort, n=8000):
    t0, first, said, u, fin = time.time(), None, None, {}, None
    async with c.stream("POST", URL + "/v1/chat/completions", json={"model": M, "stream": True, "stream_options": {"include_usage": True}, "max_tokens": n, "reasoning_effort": effort, "messages": [{"role": "user", "content": text}]}) as r:
        async for l in r.aiter_lines():
            if not l.startswith("data: {"): continue
            j = json.loads(l[6:]); u = j.get("usage") or u
            for x in j.get("choices", []):
                d = x["delta"]; fin = x.get("finish_reason") or fin
                if any(d.get(k) for k in ("content", "reasoning", "reasoning_content")): first = first or time.time()
                if d.get("content"): said = said or time.time()
    e = time.time(); o = u.get("completion_tokens", 0)
    print(f"{name:5} {effort:6} first token {1000 * ((first or e) - t0):5.0f} ms, thinking {(said or e) - (first or e):5.1f} s, total {e - t0:5.1f} s, {o:5} tokens, {o / max(e - (first or t0), .01):4.0f} tok/s, end: {fin}", flush=True)
async def main():
    async with httpx.AsyncClient(timeout=100) as c:
        for a in (("bug", BUG, "low"), ("bug", BUG, "high"), ("page", PAGE, "low"), ("page", PAGE, "high")): await one(c, *a)
asyncio.run(main())
