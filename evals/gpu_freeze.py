"""Do both models keep going when they work at the same time? gpu_freeze.py [seconds=55] [qwen4 users=8] [glimmer users=4] [turns]
With "turns" only one model works at any moment, as in the engine: one call to one, then one call to the other.
Long prompts, straight to the two servers. A server with work whose token counter stands still for 15 s is a freeze: exit code 1."""
import asyncio, random, re, sys, time
import httpx
DUR, NQ, NG = (int(sys.argv[i]) if len(sys.argv) > i else d for i, d in ((1, 55), (2, 8), (3, 4)))
S = {"qwen4": ("http://127.0.0.1:8680", "qwen4-35b-a3b", NQ, {"chat_template_kwargs": {"enable_thinking": False}}), "glimmer": ("http://127.0.0.1:8611", "muse-glimmer-1.5-30b", NG, {"reasoning_effort": "low"})}
stop, done, bad = time.time() + DUR, {k: 0 for k in S}, []
TURN = asyncio.Lock() if "turns" in sys.argv else None
async def user(c, k):
    url, m, _, extra = S[k]
    while time.time() < stop:
        text = f"[{random.random()}] " + "function step(a, b) { return a.map((x, i) => x * b[i]); } // helper for the list view\n" * random.choice([20, 150, 500]) + "\nExplain this code and rewrite it in three ways."
        if TURN: await TURN.acquire()
        try:
            r = await c.post(url + "/v1/chat/completions", json={"model": m, "max_tokens": 600, "messages": [{"role": "user", "content": text}], **extra}); r.raise_for_status(); done[k] += 1
        except Exception as e:
            if time.time() < stop: bad.append(k + " " + repr(e)[:80]); await asyncio.sleep(1)
        finally:
            if TURN: TURN.release()
async def tokens(c, k):
    try: return sum(float(x) for x in re.findall(r"^vllm:(?:generation|prompt)_tokens_total\{.*?\} ([\d.e+]+)", (await c.get(S[k][0] + "/metrics", timeout=5)).text, re.M))
    except httpx.HTTPError: return None
async def main():
    async with httpx.AsyncClient(timeout=30 if TURN else 60, limits=httpx.Limits(max_connections=100)) as c:
        jobs = [asyncio.create_task(user(c, k)) for k in S for _ in range(S[k][2])]
        last, moved, froze, t = {k: None for k in S}, {k: time.time() for k in S}, set(), 0
        while time.time() < stop and not froze:
            await asyncio.sleep(5); t += 5
            for k in S:
                n = await tokens(c, k)
                if n is not None and n != last[k]: last[k], moved[k] = n, time.time()
                elif time.time() - moved[k] > 15 and S[k][2]: froze.add(k)
            if t % (10 if DUR < 100 else 60) == 0: print(f"{t:5} s  finished {done}  errors {len(bad)}", flush=True)
        for j in jobs: j.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)
    print("FREEZE in " + ", ".join(froze) if froze else "OK", done, "errors", len(bad), bad[:2]); sys.exit(bool(froze or bad))
asyncio.run(main())
