"""Does D3 see that a change is a complaint about the last one? python evals/again_eval.py"""
import asyncio, sys, time
sys.path.insert(0, ".")
from engine.build import AGAIN, AGAIN_AT
from engine.router import Client
STILL = [("Add iphone style tab toggles", "No, the length,weight, temperature stuffs in top still dont resemble iphone menu.."), ("make the theme green", "its still blue"), ("make the buttons bigger", "they are too small even now"),
    ("add a reset button", "the reset button does nothing"), ("sort the list by date", "not sorted properly"), ("add a dark mode switch", "I dont see any switch"), ("center the title", "title is still on the left"),
    ("show a pie chart of spending", "the chart is empty"), ("make the snake faster", "faster please, I cant see any difference"), ("add sound when the timer ends", "no that's not what I meant, it should ring for 5 seconds"),
    ("let me drag cards between columns", "dragging doesnt work"), ("use a nicer font", "hmm font looks the same"), ("add iphone style tabs", "make the tabs look like real iphone tabs"), ("add a history list", "wrong, history should show the newest first")]
NEW = [("make the theme green", "Add iphone style tab toggles"), ("Add iphone style tab toggles", "add temperature in kelvin"), ("add a reset button", "now add a dark mode switch"), ("make the buttons bigger", "change the title to My Tips"),
    ("sort the list by date", "let me delete items"), ("add a dark mode switch", "great, also add a search box"), ("show a pie chart of spending", "add a monthly budget"), ("make the snake faster", "add a high score"),
    ("add sound when the timer ends", "use minutes and seconds"), ("center the title", "perfect. now make the background light grey"), ("use a nicer font", "add a button to share the result"), ("add a history list", "limit it to 10 entries"),
    ("make the theme green", "make it purple instead"), ("let me drag cards between columns", "add a fourth column called Blocked")]
async def main():
    c, t = Client(), time.time()
    async def one(last, now, want):
        a, _ = await c.decide(f"Last change the user asked for: {last}\nWhat the user says now: {now}", {"q": AGAIN})
        return a["q"]["noul"], want, last, now
    rows = sorted([await one(*x, w) for w, xs in ((True, STILL), (False, NEW)) for x in xs], reverse=True)
    for p, w, last, now in rows: print(f"{p:.3f} {'still' if w else 'new  '} {'ok ' if (p >= AGAIN_AT) == w else 'BAD'} {last} -> {now}")
    print(f"{sum((p >= AGAIN_AT) == w for p, w, *_ in rows)}/{len(rows)} right, {time.time() - t:.0f} s")
asyncio.run(main())
