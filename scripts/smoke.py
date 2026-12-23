"""Sends one small question along each kind of route, the way the engine does."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from engine.router import STANDIN, Client  # noqa: E402

ROUTES = {"brief": "qwen4", "fix_code": "glimmer", "fix_hard": "glimmer"}


async def main():
    c, bad = Client(), 0
    p, ms = await c.yes("The page background is #0b0b0c.", "Is the page background dark?", "No, it is light", "Yes, it is dark")
    print(f"{'ok  ' if p > .5 else 'FAIL'} D3 answers in {ms} ms")
    bad += p <= .5
    for step, want in ROUTES.items():
        text, call = await c.chat(step, "You answer in one word.", "What is the capital of France?", max_tokens=2000)
        good = call["model"] == want and "paris" in text.lower()
        bad += not good
        by = f" (answered by {STANDIN})" if call["standin"] else ""
        print(f"{'ok  ' if good else 'FAIL'} {step} -> {call['name']}{by}, route {call['route']}, {call['_ms']} ms")
    sys.exit(bool(bad))


asyncio.run(main())
