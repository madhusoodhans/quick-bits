"""Calls to the vLLM-SR router. The engine never names a model: it says which step it is on and the router picks."""
import asyncio
import json
import os
import re
import time
from pathlib import Path

import httpx

ROUTER = os.environ.get("ROUTER", "http://127.0.0.1:17899")
ADMIN = os.environ.get("ROUTER_ADMIN", "http://127.0.0.1:17080")
# USD per million tokens, public list prices on openrouter.ai, 2026-12-23
PRICES = {"qwen4": {"in": 0.02, "out": 0.15}, "glimmer": {"in": 0.30, "out": 1.20}}
NAMES = {"qwen4": "Qwen4", "glimmer": "Glimmer"}
CONFIG = Path(__file__).parent.parent / "router/config.yaml"
GLIMMER_LIVE = CONFIG.exists() and "quickbits-glimmer:" in CONFIG.read_text()       # what router/up.sh applied last
LOGIC_AT = float(re.search(r"^LOGIC_AT = ([\d.]+)", (Path(__file__).parent.parent / "router/make_config.py").read_text(), re.M)[1])      # the router's cut-off, shown on screen
STANDIN = None if GLIMMER_LIVE else "Qwen4"


def find(o, key):
    if isinstance(o, dict):
        if key in o:
            return o[key]
        o = list(o.values())
    if isinstance(o, list):
        for x in o:
            r = find(x, key)
            if r is not None:
                return r


GPU = asyncio.Lock()        # one model call at a time: Qwen4 and Glimmer share a GPU that freezes when both work at once


class ModelError(Exception):
    """A model call failed, in words a visitor can read."""


class Client:
    def __init__(self):
        self.http = httpx.AsyncClient(base_url=ROUTER, timeout=httpx.Timeout(300, connect=5))

    async def chat(self, *a, **kw):
        async with GPU:
            try:
                return await self._chat(*a, **kw)
            except BaseException:
                await asyncio.shield(asyncio.sleep(1))       # the server needs a moment to drop a call that was stopped
                raise

    async def _chat(self, step, system, user, on_text=None, max_tokens=12000, schema=None, temperature=0.4, on_route=None):
        """Streams one LLM call. Returns (text, call) where call is the `call` object in docs/API.md."""
        body = {"model": "quickbits/build", "stream": True, "stream_options": {"include_usage": True}, "max_tokens": max_tokens,
                "temperature": temperature, "metadata": {"op_step": step},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "out", "schema": schema}}
        t0, first, text, usage, finish = time.time(), None, [], {}, None
        try:
            async with self.http.stream("POST", "/v1/chat/completions", json=body, headers={"x-vsr-debug": "true"}) as r:
                if r.status_code != 200:
                    detail = (await r.aread())[:300].decode("utf8", "replace")
                    print("chat", step, r.status_code, detail, flush=True)
                    raise ModelError("The model could not answer this step.")
                h = r.headers
                key = "glimmer" if "glimmer" in (h.get("x-vsr-selected-model") or "").lower() else "qwen4"
                standin = STANDIN if key == "glimmer" else None
                route = h.get("x-vsr-selected-decision") or ""
                if on_route:        # the router's own record of this decision is ready before the first token
                    trace = h.get("x-vsr-trace") or ""
                    took = re.search(r"routing_latency_ms=([\d.]+)", trace)
                    on_route({"model": key, "name": NAMES[key], "standin": standin, "route": route, "tokens_in": 0, "tokens_out": 0, "ttft_ms": None, "tok_s": None, "cost_usd": 0},
                             {"route_ms": round(float(took[1])) if took else None, "thinking": "reasoning=on" in trace, "score": await self.router_score(h.get("x-vsr-replay-id"))})
                async for line in r.aiter_lines():
                    if not line.startswith("data: ") or line.endswith("[DONE]"):
                        continue
                    j = json.loads(line[6:])
                    if j.get("error"):
                        raise ModelError("The model stopped in the middle of its answer.")
                    usage = j.get("usage") or usage
                    for c in j.get("choices", []):
                        d = c.get("delta") or {}
                        finish = c.get("finish_reason") or finish
                        if first is None and any(d.get(k) for k in ("content", "reasoning", "reasoning_content")):
                            first = time.time()
                        if d.get("content"):
                            text.append(d["content"])
                            if on_text:
                                on_text(d["content"])
        except httpx.HTTPError as e:
            print("chat", step, type(e).__name__, e, flush=True)
            raise ModelError("The router or the model could not be reached.") from None
        end = time.time()
        paid = PRICES["qwen4" if standin else key]
        i, o = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        call = {"model": key, "name": NAMES[key], "standin": standin, "route": route,
                "tokens_in": i, "tokens_out": o, "cached": (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0, "ttft_ms": round((first - t0) * 1000) if first else None,
                "tok_s": round(o / (end - first)) if first and end > first else None,
                "cost_usd": (i * paid["in"] + o * paid["out"]) / 1e6, "_ms": round((end - t0) * 1000), "_cut": finish == "length"}
        return "".join(text), call

    async def router_score(self, replay):
        """The D3 score the router itself used to route this call (p that the request needs real logic), or None."""
        try:
            r = await self.http.get(f"{ADMIN}/api/v1/observability/replays/{replay}", timeout=1)
            return find(r.json(), "signal_values").get("systemone:logic")
        except (httpx.HTTPError, ValueError, AttributeError):
            return None

    async def decide(self, state, questions):
        """D3 yes/no and choice questions. Returns ({name: answer}, ms)."""
        t = time.time()
        for attempt in range(3):
            try:
                r = await self.http.post("/v1/systemone", json={"model": "quickbits/decide", "state": state, "questions": questions}, timeout=60)
                if r.status_code == 200:
                    return r.json()["answers"], round((time.time() - t) * 1000)
                print("decide", r.status_code, r.text[:300], flush=True)
            except httpx.HTTPError as e:
                print("decide", type(e).__name__, flush=True)
            await asyncio.sleep(1 + attempt)
        raise ModelError("D3 could not answer.")

    async def yes(self, state, instructions, no, yes):
        a, ms = await self.decide(state, {"q": {"type": "noul", "instructions": instructions, "criteria": {"false": no, "true": yes}}})
        return a["q"]["noul"], ms


class Tap:
    """A client for D3 questions that keeps what was asked, read and answered, so the screen can show how D3 decided."""
    def __init__(self, client):
        self.client, self.how = client, None

    async def decide(self, state, questions):
        a, ms = await self.client.decide(state, questions)
        name = list(questions)[-1]
        self.how = explain(state, questions[name], a[name])
        return a, ms

    yes = Client.yes


def explain(state, q, a):
    if q["type"] == "noul":
        options = [{"name": "Yes", "p": a["noul"], "text": q["criteria"]["true"]}, {"name": "No", "p": 1 - a["noul"], "text": q["criteria"]["false"]}]
    else:
        options = sorted(({"name": k, "p": p, "text": q["criteria"].get(k, "")} for k, p in a["probabilities"].items()), key=lambda o: -o["p"])
    return {"asked": q["instructions"], "read": state[:1200], "kind": q["type"], "options": [{**o, "p": round(o["p"], 3)} for o in options], "zones": []}
