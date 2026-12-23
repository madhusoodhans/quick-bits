"""Web server: the API in docs/API.md, the built UI, and the generated apps. Run: ./run.sh"""
import asyncio
import json
import os
import re
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path
from statistics import median

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import judge
from .browser import CSP, Browser, inline
from .build import LIMIT_S, Run, new_build, new_rule, savings
from .prompts import GUIDES
from .files import NAMES
from .router import GLIMMER_LIVE, LOGIC_AT, PRICES, STANDIN, Client, ModelError

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "builds"
EXAMPLES = [("simple", "Tip", "A tip calculator that splits the bill between friends"), ("simple", "Timer", "A countdown timer with start, pause and reset"), ("simple", "Converter", "A unit converter for length, weight and temperature"),
            ("simple", "Tasks", "A to-do list where I can tick things off and filter"), ("simple", "BMI", "A BMI calculator with a clear explanation of the result"),
            ("medium", "Quiz", "A quiz about the planets with a score at the end"), ("medium", "Expenses", "An expense splitter that works out who owes whom with the fewest payments"), ("medium", "Habits", "A habit tracker with streaks and a weekly chart"),
            ("medium", "Recipe", "A pancake recipe card with a servings slider that scales the ingredients"), ("medium", "Budget", "A monthly budget planner with categories and a bar chart of the spending"),
            ("hard", "Kanban", "A kanban board with drag and drop between columns"), ("hard", "Memory", "A memory matching card game with levels and a best score"), ("hard", "Sudoku", "A sudoku with hints and a solver"),
            ("hard", "Tic tac toe", "Tic tac toe against a computer that never loses"), ("hard", "Connect four", "Connect four for two players with win detection")]
BUILDS, FILES, KINDS, SUBS, TASKS = {}, {}, {}, {}, {}
QUEUE: list = []
WAKE = asyncio.Event()
client, browser = Client(), Browser()


def folder(bid):
    return DATA / bid


def save(b, files, n):
    d = folder(b["id"])
    d.mkdir(parents=True, exist_ok=True)
    if files is not None:
        FILES[b["id"], n] = files
        (d / f"v{n}").mkdir(exist_ok=True)
        for k, t in files.items():
            (d / f"v{n}" / k).write_text(t)
    tmp = d / "build.json.tmp"
    tmp.write_text(json.dumps({"build": b, "kinds": KINDS.get(b["id"], {})}))
    tmp.replace(d / "build.json")


def load():
    for p in sorted(DATA.glob("*/build.json")):
        try:
            j = json.loads(p.read_text())
        except ValueError:
            continue
        b = j["build"]
        if b["status"] in ("running", "queued"):
            b["status"], b["error"] = "stopped", "The demo was restarted."
            for s in b["steps"]:
                if s["status"] == "running":
                    s["status"] = "stopped"
            for r in b.get("requests", []):
                if r["status"] in ("routing", "answering"):
                    r["status"], r["ms"] = "stopped", r["ms"] or 0
        b["savings"] = savings(b["requests"])
        BUILDS[b["id"]], KINDS[b["id"]] = b, j.get("kinds", {})


def files_of(bid, n):
    if (bid, n) not in FILES:
        d = folder(bid) / f"v{n}"
        if not d.is_dir():
            raise HTTPException(404, "No such version")
        FILES[bid, n] = {k: (d / k).read_text() if (d / k).exists() else "" for k in NAMES}
    return FILES[bid, n]


LIVE = {}      # what the live code view shows now, for a browser that connects in the middle


def emit(bid, event):
    if event["type"] == "code":
        d = LIVE.setdefault(bid, {})
        d[event["file"]] = ("" if event["reset"] else d.get(event["file"], "")) + event["text"]
    data = json.dumps(event)
    for q in SUBS.get(bid, ()):
        q.put_nowait(data)


async def worker():
    while True:
        while not QUEUE:
            WAKE.clear()
            await WAKE.wait()
        bid, job = QUEUE.pop(0)
        positions()
        b = BUILDS[bid]
        run = Run(b, files_of(bid, b["version"]) if b["version"] else {}, client, browser, lambda e: emit(bid, e), save, KINDS.setdefault(bid, {}))
        run.trace = lambda x: (DATA.parent / "tests.jsonl").open("a").write(json.dumps(x) + "\n")
        t = TASKS[bid] = asyncio.create_task(run.run(job))
        await asyncio.wait([t])
        TASKS.pop(bid, None)
        LIVE.pop(bid, None)


def positions():
    for i, (bid, _) in enumerate(QUEUE):
        BUILDS[bid]["queue_position"] = i + 1
        emit(bid, {"type": "build", "build": BUILDS[bid]})


def enqueue(b, job):
    b["status"] = "queued"
    QUEUE.append((b["id"], job))
    positions()
    WAKE.set()


@asynccontextmanager
async def life(_):
    DATA.mkdir(parents=True, exist_ok=True)
    load()
    session_start()
    await browser.start()
    ts = [asyncio.create_task(worker()) for _ in range(int(os.environ.get("WORKERS", "1")))]      # 1 for the demo: timings stay honest
    yield
    for t in ts:
        t.cancel()
    await browser.stop()


app = FastAPI(lifespan=life, docs_url=None, redoc_url=None)


class NewBuild(BaseModel):
    prompt: str
    rules: list[str] = []


class Text(BaseModel):
    text: str


def clean(t, n, what):
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        raise HTTPException(400, f"Type {what} first.")
    if len(t) > n:
        raise HTTPException(400, f"Keep it under {n} characters.")
    return t


VALID = {}      # text of a rule that passed -> its kind, so it is asked about once


async def accept(text, have):
    """The one gate every rule goes through. Returns (text, kind) or raises what is wrong with it."""
    t = clean(text, 200, "a rule")
    same = lambda: t.lower().rstrip(".!") in [h.lower().rstrip(".!") for h in have]
    if same():
        raise HTTPException(400, "This session already has that rule.")
    if len(have) >= 10:
        raise HTTPException(400, "Use at most 10 rules.")
    if t.lower() not in VALID:
        try:
            kind, wrong, _, _ = await judge.validate(client, t)
        except ModelError:
            raise HTTPException(503, "D3 can't check the rule right now. Try again.")
        if wrong:
            raise HTTPException(400, wrong)
        VALID[t.lower()] = kind
    return t, VALID[t.lower()]


def get(bid):
    if bid not in BUILDS:
        raise HTTPException(404, "No such build")
    return BUILDS[bid]


def idle(b):
    if b["status"] in ("running", "queued"):
        raise HTTPException(409, "Wait until the build has finished.")
    if not b["version"]:
        raise HTTPException(409, "There is no app to change yet.")


@app.exception_handler(HTTPException)
async def plain(_, e):
    from fastapi.responses import JSONResponse
    return JSONResponse({"error": e.detail}, e.status_code)


@app.get("/api/config")
def config():
    return {"limit_s": LIMIT_S, "cutoff": LOGIC_AT, "prices": PRICES, "skills": GUIDES, "examples": [{"prompt": p, "level": l, "label": n} for l, n, p in EXAMPLES], "models": [
        {"key": "qwen4", "name": "Qwen4", "role": "Plans, simple apps and quick fixes", "live": True},
        {"key": "glimmer", "name": "Glimmer", "role": "Apps with real logic, and repairs", "live": GLIMMER_LIVE, **({"standin": STANDIN} if STANDIN else {})},
        {"key": "d3", "name": "D3", "role": "Small decisions and your rules", "live": True}]}


LITE = ("op", "route", "model", "standin", "status", "ms", "tokens_in", "tokens_out", "cached", "route_ms", "ttft_ms", "tok_s")
SESSION = DATA.parent / "session.json"


def session_start():
    if not SESSION.exists():
        SESSION.parent.mkdir(parents=True, exist_ok=True)
        SESSION.write_text(json.dumps({"since": time.time()}))
    return json.loads(SESSION.read_text())["since"]


@app.get("/api/session")
def session():
    """Every build since the session began, added up."""
    since = session_start()
    bs = [b for b in sorted(BUILDS.values(), key=lambda b: b["created"]) if b["created"] >= since]
    rs = [r for b in bs for r in b["requests"]]
    d3 = [d["ms"] for b in bs for s in b["steps"] for d in s["decisions"] if d["ms"]]
    return {"since": since, "builds": len(bs), "d3_questions": sum(b["totals"]["d3_questions"] for b in bs), "d3_ms": round(median(d3)) if d3 else None, "requests": [{k: r.get(k) for k in LITE} for r in rs], "savings": savings(rs)}


@app.post("/api/session/new")
def new_session():
    SESSION.write_text(json.dumps({"since": time.time()}))
    return session()


@app.get("/api/builds")
def builds():
    return [{"id": b["id"], "prompt": b["prompt"], "title": b["title"], "status": b["status"], "created": b["created"], "ms": b["totals"]["ms"]}
            for b in sorted(BUILDS.values(), key=lambda b: -b["created"])]


@app.post("/api/builds")
async def create(x: NewBuild):
    prompt = clean(x.prompt, 500, "what you want to build")
    rules = []
    for t in x.rules:
        rules.append(await accept(t, [r for r, _ in rules]))
    b = new_build(secrets.token_hex(5), prompt, [t for t, _ in rules])
    KINDS[b["id"]] = {r["id"]: kind for r, (_, kind) in zip(b["rules"], rules)}
    BUILDS[b["id"]] = b
    save(b, None, None)
    enqueue(b, {"do": "build"})
    return b


@app.get("/api/builds/{bid}")
def one(bid: str):
    return get(bid)


@app.get("/api/builds/{bid}/files")
def files(bid: str, v: int | None = None):
    b = get(bid)
    return files_of(bid, v or b["version"])


@app.get("/api/builds/{bid}/events")
async def events(bid: str):
    b = get(bid)

    async def stream():
        q = asyncio.Queue()
        SUBS.setdefault(bid, set()).add(q)
        try:
            yield f"data: {json.dumps({'type': 'build', 'build': b})}\n\n"
            for f, t in list(LIVE.get(bid, {}).items()):
                yield f"data: {json.dumps({'type': 'code', 'file': f, 'text': t, 'reset': True})}\n\n"
            while True:
                try:
                    yield f"data: {await asyncio.wait_for(q.get(), 15)}\n\n"
                except TimeoutError:
                    yield 'data: {"type":"ping"}\n\n'
        finally:
            SUBS[bid].discard(q)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"cache-control": "no-store", "x-accel-buffering": "no"})


@app.post("/api/builds/{bid}/change")
async def change(bid: str, x: Text):
    b = get(bid)
    idle(b)
    enqueue(b, {"do": "change", "text": clean(x.text, 500, "the change you want")})
    return b


@app.post("/api/builds/{bid}/rules")
async def add_rule(bid: str, x: Text):
    b = get(bid)
    have = [r["text"] for r in b["rules"]]
    text, kind = await accept(x.text, have)
    if [r["text"] for r in b["rules"]] != have:       # another one was added or removed meanwhile
        text, kind = await accept(text, [r["text"] for r in b["rules"]])
    r = new_rule(b.get("rule_n", max([int(r["id"][1:]) for r in b["rules"]], default=0)) + 1, text)
    b["rule_n"] = int(r["id"][1:])      # ids are never used twice, or a new rule would inherit a removed one's kind
    KINDS.setdefault(bid, {})[r["id"]] = kind
    b["rules"].append(r)
    save(b, None, None)
    if b["status"] in ("running", "queued"):
        emit(bid, {"type": "build", "build": b})      # the running build's next check picks it up
    elif b["version"]:
        enqueue(b, {"do": "rules"})
    return b


@app.delete("/api/builds/{bid}/rules/{rid}")
async def drop_rule(bid: str, rid: str):
    b = get(bid)
    b["rules"] = [r for r in b["rules"] if r["id"] != rid]
    if b["status"] == "issues" and not any(x["status"] == "fail" for x in b["rules"] + b["checks"]) and not b["error"]:
        b["status"] = "done"
    save(b, None, None)
    emit(bid, {"type": "build", "build": b})
    return b


@app.post("/api/builds/{bid}/stop")
async def stop(bid: str):
    b = get(bid)
    if bid in TASKS:
        t = TASKS[bid]
        t.cancel()
        await asyncio.wait([t], timeout=5)
    elif b["status"] == "queued":
        QUEUE[:] = [q for q in QUEUE if q[0] != bid]
        b["status"], b["queue_position"] = "stopped", None
        save(b, None, None)
        positions()
        emit(bid, {"type": "build", "build": b})
    return b


class NewRule(BaseModel):
    text: str
    have: list[str] = []


@app.post("/api/rules/check")
async def check_rule(x: NewRule):
    text, kind = await accept(x.text, x.have)
    return {"text": text, "how": judge.HOW[kind]}


@app.get("/apps/{bid}/{n}/", response_class=HTMLResponse)
def show_app(bid: str, n: int, device: str = ""):
    get(bid)
    phone = device == "iphone"
    return HTMLResponse(inline(files_of(bid, n), phone, phone), headers={"content-security-policy": CSP, "cache-control": "no-store"})


if (ROOT / "web" / "index.html").exists():
    app.mount("/", StaticFiles(directory=ROOT / "web", html=True))
