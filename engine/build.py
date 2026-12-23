"""One build: brief, write, check, fix, done. Follow-up changes and added rules run through the same check and fix loop."""
import asyncio
import json
import time
from statistics import median

from . import judge
from .browser import STUCK, iphone
from .files import NAMES, Live, apply_edits, parse_files, show
from .prompts import BRIEF, BRIEF_SCHEMA, EDIT, FORMAT, LIMITS, REFEREE, REFEREE_SCHEMA, REFEREE_SHORT, SHORT_NOTE, REWRITE, RETRY, RULES, SKILLS, TEST, TEST_SCHEMA, WRITE, DESIGN, DESIGN_SCHEMA, PALETTES, ROLES, BASE, guides, tokens
from .router import GLIMMER_LIVE, LOGIC_AT, PRICES, ModelError, Tap, explain

LIMIT_S = 600
MAX_FIXES = 3
THINK_REFEREE, THINK_EDIT = (8000, 16000) if GLIMMER_LIVE else (3000, 6000)      # room for thinking and the answer on the routes that think hard. Qwen4 loops when it gets more


AGAIN_TASK = """
This was asked before and the result was not right yet. The earlier requests, oldest first:
{before}
Work out why the app still does not give what the user wants, and do it differently this time. Do not repeat a small variation of what is there now."""
LOGIC = {"type": "noul", "instructions": "Does this web app need complex programming logic?", "criteria": {     # as in router/make_config.py, for the screen
    "false": "No: a form, a list, a converter, a timer or a display with a few lines of logic", "true": "Yes: drag and drop, a game with rules, an algorithm, charts, or many linked pieces of state"}}


def savings(requests):
    """Routing compared with Glimmer for every request. Cost: the same tokens at list prices. Time: needs Glimmer's own measured speed."""
    done = [r for r in requests if r["status"] == "done"]
    price = lambda m, r: (r["tokens_in"] * PRICES[m]["in"] + r["tokens_out"] * PRICES[m]["out"]) / 1e6
    usd, base = sum(price(r["model"], r) for r in done), sum(price("glimmer", r) for r in done)
    ms, base_ms = sum(r["ms"] for r in done), None
    real = [r for r in done if r["model"] == "glimmer" and not r["standin"] and r["tok_s"] and r["ttft_ms"] is not None]
    if real:
        speed, first = median(r["tok_s"] for r in real), median(r["ttft_ms"] for r in real)
        base_ms = round(sum(r["ms"] if r["model"] == "glimmer" else first + r["tokens_out"] / speed * 1000 for r in done))
    pct = lambda a, b: round(100 * (1 - a / b), 1) if b else None
    return {"usd": usd, "baseline_usd": base, "cost_pct": pct(usd, base), "ms": ms, "baseline_ms": base_ms, "time_pct": pct(ms, base_ms)}


def verdicts(text):
    """The referee's answer by item. Glimmer's server does not enforce the JSON format, so the last JSON in the text that fits is used."""
    found, i = {}, text.find("{")
    while i >= 0:
        try:
            x, end = json.JSONDecoder().raw_decode(text, i)
        except ValueError:
            i = text.find("{", i + 1)
            continue
        good = [v for v in (x.get("items") if isinstance(x.get("items"), list) else [x]) if isinstance(v, dict) and isinstance(v.get("item"), int) and isinstance(v.get("app_is_wrong"), bool)]
        found.update({v["item"] - 1: {**v, "why": str(v.get("why") or "")[:300]} for v in good})
        i = text.find("{", end)
    return found


def new_build(bid, prompt, rules):
    return {"id": bid, "prompt": prompt, "title": None, "status": "queued", "error": None, "queue_position": None, "created": time.time(), "started": None,
            "ended": None, "limit_s": LIMIT_S, "brief": None, "design": None, "steps": [], "requests": [], "version": 0, "versions": [], "checks": [],
            "rules": [new_rule(i + 1, t) for i, t in enumerate(rules)],
            "totals": {"ms": 0, "calls": 0, "tokens_in": 0, "tokens_out": 0, "d3_questions": 0, "cost_usd": 0, "by_model": []},
            "savings": savings([])}


def new_rule(n, text):
    return {"id": f"r{n}", "text": text, "status": "pending", "evidence": "", "by": None, "fixed": False}


AGAIN = {"type": "noul", "instructions": "Is the user saying that the last change did not work or is still not right?", "criteria": {
    "false": "No: they ask for something new or different", "true": "Yes: they complain about the last change, repeat it, or say what is still wrong with it"}}
AGAIN_AT = 0.5    # evals/again_eval.py
TORN = 0.65       # D3 p(rule broken) under this, after a fix was tried, means that D3 cannot tell


class Run:
    """Works on one build. `save(build, files)` persists a version, `emit(event)` tells the browser."""
    def __init__(self, b, files, client, browser, emit, save, kinds):
        self.b, self.files, self.client, self.browser, self._emit, self.save, self.kinds = b, files, client, browser, emit, save, kinds
        self.round = max([s["round"] for s in b["steps"]], default=0)
        self.t0 = time.time()
        self.base_ms = b["totals"]["ms"]
        self.tests = None
        self.trace = None
        self.hard = False         # this round was escalated: nothing in it goes back to the quick model
        self.tried = set()        # checks and rules that a fix was tried for

    # ---- bookkeeping
    def push(self):
        self.b["totals"]["ms"] = self.base_ms + round((time.time() - self.t0) * 1000)
        self._emit({"type": "build", "build": self.b})

    def step(self, kind, title, reason):
        s = {"id": len(self.b["steps"]) + 1, "kind": kind, "round": self.round, "status": "running", "title": title, "reason": reason,
             "started": time.time(), "ms": None, "call": None, "decisions": [], "notes": []}
        self.b["steps"].append(s)
        self.push()
        return s

    def end(self, s, status="done", reason=None):
        s["status"], s["ms"] = status, round((time.time() - s["started"]) * 1000)
        if reason:
            s["reason"] = reason
        self.push()

    def d3(self, s, question, answer, p, ms, how=None, zones=()):
        """how: what D3 was asked, read and answered. zones: what each part of the 0-1 scale leads to, as (up to, name)."""
        if how:
            how = {**how, "zones": [{"to": t, "name": n} for t, n in zones]}
        s["decisions"].append({"question": question, "answer": answer, "p": round(p, 3), "ms": ms, "at": time.time(), "how": how})
        self.b["totals"]["d3_questions"] += 1

    def rules_text(self):
        return RULES.format(rules="\n".join("- " + r["text"] for r in self.b["rules"])) if self.b["rules"] else ""

    def brief_text(self):
        x = self.b["brief"]
        return f"{x['name']}: {x['summary']}\nFeatures: " + "; ".join(x["features"]) + "\nIt must do this:\n" + "\n".join("- " + c["text"] for c in self.b["checks"] if c["group"] == "does")

    async def call(self, s, step, system, user, code=False, send=None, **kw):
        live = Live(lambda f, t, r: self._emit({"type": "code", "file": f, "text": t, "reset": r})) if code else None
        before = s["call"]
        q = {"id": len(self.b["requests"]) + 1, "step": s["id"], "round": self.round, "op": step, "at": time.time(), "status": "routing", "ms": None, "route": None, "model": None, "name": None,
             "standin": None, "score": None, "thinking": False, "route_ms": None, "ttft_ms": None, "tok_s": None, "tokens_in": 0, "tokens_out": 0, "cached": 0, "cost_usd": 0}
        self.b["requests"].append(q)
        self.push()

        def routed(c, how):
            if not before:
                s["call"] = c
            q.update(c, **how, status="answering")
            if step in ("write", "change") and how["score"] is not None:
                self.d3(s, "Does this need complex programming logic?", "To Glimmer" if c["model"] == "glimmer" else "To Qwen4", how["score"], 0,
                        explain(user, LOGIC, {"noul": how["score"]}), ((LOGIC_AT, "Qwen4"), (1, "Glimmer")))
            self.push()
        try:
            text, c = await self.client.chat(send or step, system, user, on_text=live, on_route=routed, **kw)
        except BaseException as e:
            q.update(status="stopped" if isinstance(e, asyncio.CancelledError) else "failed", ms=round((time.time() - q["at"]) * 1000))
            raise
        if live:
            live.end()
        ms = c.pop("_ms")
        cut = c.pop("_cut")
        q.update(c, ms=ms, status="done")
        self.b["savings"] = savings(self.b["requests"])
        if before:      # a retry inside the same step adds up
            for k in ("tokens_in", "tokens_out", "cost_usd"):
                c[k] += before[k]
        s["call"] = c
        self.count(c, ms)
        return text, cut

    def count(self, c, ms):
        t = self.b["totals"]
        by = {}
        for s in self.b["steps"]:
            x = s["call"]
            if not x:
                continue
            m = by.setdefault(x["model"], {"key": x["model"], "name": x["name"], "calls": 0, "tokens_in": 0, "tokens_out": 0, "ms": 0, "cost_usd": 0})
            m["calls"] += 1
            m["ms"] += s["ms"] or round((time.time() - s["started"]) * 1000)
            for k in ("tokens_in", "tokens_out", "cost_usd"):
                m[k] += x[k]
        t["by_model"] = list(by.values())
        t["calls"] += 1
        for k in ("tokens_in", "tokens_out", "cost_usd"):
            t[k] = sum(m[k] for m in by.values())

    def new_version(self, files, note):
        self.files = files
        n = max([v["n"] for v in self.b["versions"]], default=0) + 1
        self.b["versions"].append({"n": n, "note": note})
        self.b["version"] = n
        self.save(self.b, files, n)
        self.push()

    # ---- steps
    async def brief(self):
        s = self.step("brief", "Planning the app", "Planning is a quick step, so it goes to Qwen4.")
        text, _ = await self.call(s, "brief", BRIEF + self.rules_text(), "App request: " + self.b["prompt"], schema=BRIEF_SCHEMA, max_tokens=1200, temperature=0.2)
        x = json.loads(text)
        self.b["brief"] = {k: x[k] for k in ("name", "summary", "features")}
        self.b["title"] = x["name"]
        self.b["skills"] = s["skills"] = list(dict.fromkeys(x["skills"]))
        self.b["checks"] = [{"id": "w1", "group": "works", "text": "Opens without errors", "status": "pending", "evidence": "", "by": "code", "fixed": False},
            {"id": "w2", "group": "works", "text": "Fits the iPhone screen", "status": "pending", "evidence": "", "by": "code", "fixed": False}] + [
            {"id": f"d{i + 1}", "group": "does", "text": t, "status": "pending", "evidence": "", "by": "d3", "fixed": False} for i, t in enumerate(x["must_do"])]
        s["notes"] = [{"text": t} for t in x["features"]]
        self.end(s)

    def routed(self, s, simple, complex_):
        glimmer = s["call"]["model"] == "glimmer"
        return complex_ if glimmer else simple

    async def design(self):
        s = self.step("design", "Designing the look", "A small job with a clear guide, so it goes to Qwen4.")
        text, _ = await self.call(s, "design", DESIGN.format(palettes="\n".join(f"- {k}: {v[0]}" for k, v in PALETTES.items()), skill=SKILLS["design"], guides=guides(self.use(s)), brief=self.brief_text(), rules=self.rules_text()),
                                  "App request: " + self.b["prompt"], schema=DESIGN_SCHEMA, max_tokens=1500, temperature=0.5)
        x = json.loads(text)
        self.b["design"] = {**x, "colours": dict(zip(ROLES, PALETTES[x["palette"]][1].split()))}
        self.end(s)

    def use(self, s):
        """The design guides picked for this app. Noted on the step, so the Steps tab can show them."""
        s["skills"] = self.b.get("skills") or []
        return s["skills"]

    def design_text(self):
        x = self.b["design"]
        return f"Layout: {x['layout']}\nLargest element: {x['focus']}\nParts from the top:\n" + "\n".join("- " + c for c in x["components"]) + "\nFinishing touches:\n" + "\n".join("- " + c for c in x["details"]) + f"\nBefore use: {x['empty']}"

    async def write(self):
        s = self.step("write", "Writing the app", "D3 is deciding how much programming this app needs.")
        system = WRITE.format(limits=LIMITS, code=SKILLS["code"], skill=SKILLS["design"], polish=SKILLS["polish"], guides=guides(self.use(s)), design=self.design_text(), base=BASE, tokens=tokens(self.b["design"]["palette"], self.b["design"]["shape"]), brief=self.brief_text(), rules=self.rules_text(), format=FORMAT)
        for _ in range(2):
            text, cut = await self.call(s, "write", system, "App request: " + self.b["prompt"], code=True, max_tokens=24000)
            files = parse_files(text)
            if "index.html" in files and not cut:
                break
        else:
            raise ModelError("The model did not return a complete app.")
        self.end(s, reason=self.routed(s, "D3 says this app needs only simple logic, so Qwen4 writes it.", "D3 says this app needs real programming logic, so it goes to Glimmer."))
        s["notes"] = [{"text": f"{n}: {files.get(n, '').count(chr(10))} lines"} for n in NAMES]
        files["styles.css"] = BASE + "\n" + files.get("styles.css", "")
        self.new_version(iphone({n: files.get(n, "") for n in NAMES}, self.b["title"], self.b["design"]["colours"]["background"]), "First version")

    async def check(self, only_rules=False):
        """Fills in the status of every check and rule. Returns the number that fail."""
        s = self.step("check", "Checking the app", "The app runs in a hidden browser, and D3 judges what was seen.")
        b = self.b
        look = await self.browser.look(self.files)
        old = {x["id"]: x["status"] for x in b["checks"] + b["rules"]}

        async def features():
            todo = [c for c in b["checks"] if c["group"] == "does"]
            if only_rules or look["errors"] and not look["elements"]:
                return
            await self.plan_tests(s, todo)
            await asyncio.gather(*(self.try_feature(s, c) for c in todo))
            again = [c for c in todo if c["status"] != "pass" and c["id"] in self.played]
            if again:       # the test may be wrong, not the app: one chance to correct it
                await self.plan_tests(s, again, "\n".join(f"{i + 1}. steps: {json.dumps(self.played[c['id']][0])}\nresult: " + "\n".join(self.played[c["id"]][1]) for i, c in enumerate(again)))
                await asyncio.gather(*(self.try_feature(s, c) for c in again))

        async def rule(r):
            if r["id"] not in self.kinds:
                tap = Tap(self.client)
                kind, _, p, ms = await judge.validate(tap, r["text"])      # only rules saved before they were validated up front
                kind = self.kinds[r["id"]] = kind or "untestable"
                self.d3(s, f"What shows whether \"{r['text']}\" holds?", kind, p, ms, tap.how)
            tap = Tap(self.client)
            st, ev, by, p, ms = await judge.judge_rule(tap, r["text"], self.kinds[r["id"]], look, self.files)
            if p is not None:
                self.d3(s, f"Does the page break the rule \"{r['text']}\"?", {"fail": "Yes", "pass": "No", "unsure": "Not sure"}[st], p, ms, tap.how,
                        ((judge.MIXED if tap.how["kind"] == "choice" else judge.FOLLOWED, "Followed"), (judge.BROKEN, "Not sure"), (1, "Broken")))
            if st == "fail" and p is not None and p < TORN and r["id"] in self.tried:      # one fix did not settle it, and more would be guessing
                st = "unsure"
            self.mark(r, st, ev, by, old)
        w = b["checks"][0]
        self.mark(w, "fail" if look["errors"] else "pass", "; ".join(look["errors"][:3]) or f"No errors, {look['elements']} elements on the page", "code", old)
        fits = next((c for c in b["checks"] if c["id"] == "w2"), None)      # builds made before the iPhone view do not have it
        if fits:
            over = look["overflow"]
            out = look.get("out") or []
            self.mark(fits, "fail" if over > 1 or out else "pass", f"Sticks out at the right edge of the screen: {', '.join(out)}" if out else f"The page is {over} px wider than the screen (402 px). Too wide: {', '.join(look.get('wide', []))}" if over > 1 else "402 points wide, no sideways scrolling", "code", old)
        await asyncio.gather(features(), *(rule(r) for r in b["rules"]))
        bad = [x for x in b["checks"] + b["rules"] if x["status"] == "fail"]
        s["notes"] = [{"text": x["text"], "status": x["status"]} for x in b["checks"] + b["rules"]]
        self.end(s, reason=self.verdict() if not bad else f"{len(bad)} {'thing needs' if len(bad) == 1 else 'things need'} fixing: " + "; ".join(x["text"] for x in bad[:3]))
        return len(bad)

    def verdict(self):
        n = sum(x["status"] == "unsure" for x in self.b["checks"] + self.b["rules"])
        return "Every check passed." if not n else f"Nothing failed, but {n} {'check' if n == 1 else 'checks'} could not be confirmed."

    def mark(self, x, status, ev, by, old):
        if status == "pass" and (old.get(x["id"]) == "fail" or x["fixed"]):
            x["fixed"] = True
        elif status == "fail":
            x["fixed"] = False
        x["status"], x["evidence"], x["by"] = status, ev[:600], by
        self.push()

    async def plan_tests(self, s, todo, played=None):
        items = "\n".join(f"{i + 1}. {c['text']}" for i, c in enumerate(todo))
        text, _ = await self.call(s, "test", TEST.replace("{retry}", RETRY.replace("{played}", played) if played else "").replace("{items}", items).replace("{files}", show(self.files)), "Write the tests for the items listed above.", schema=TEST_SCHEMA | {"properties": {"tests": {**TEST_SCHEMA["properties"]["tests"], "minItems": len(todo), "maxItems": len(todo)}}}, max_tokens=5000, temperature=0)
        try:
            self.tests = {t["item"] - 1: t for t in json.loads(text)["tests"]}
        except ValueError:
            self.tests = {}
        if not played:
            self.played = {}
        self.order = {c["id"]: i for i, c in enumerate(todo)}

    async def try_feature(self, s, c):
        old = {c["id"]: c["status"]}
        t = self.tests.get(self.order[c["id"]])
        if not t or not t["steps"]:
            return self.mark(c, "unsure", "No test could be planned for this", "code", old)
        log, errors, problem = await self.browser.try_out(self.files, t["steps"])
        self.played[c["id"]] = (t["steps"], log + ([problem] if problem else []))
        if errors:
            return self.mark(c, "fail", "Error while using it: " + errors[0], "code", old)
        if problem:
            # a control that is there but cannot be used may be a dead app: that counts as failed until the second opinion says otherwise
            return self.mark(c, "fail" if STUCK in problem else "unsure", f"The test could not be played: {problem}", "code", old)
        tap = Tap(self.client)
        st, by, note, p, ms = await judge.judge_feature(tap, c["text"], t["expect"], t["shows"], log)
        if self.trace:
            self.trace({"build": self.b["id"], "version": self.b["version"], "text": c["text"], "expect": t["expect"], "shows": t["shows"], "steps": t["steps"], "log": log, "p": p, "status": st})
        if p is not None:
            self.d3(s, f"Did it work: \"{c['text']}\"?", {"pass": "Yes", "fail": "No", "unsure": "Not sure"}[st], p, ms, tap.how, ((judge.WORKS_NOT if t["shows"] else judge.WORKS, "Not sure"), (1, "Works")))
        last = next((l for l in reversed(log[:-1]) if "nothing on the page changed" not in l), log[-1])
        self.mark(c, st, f"{note}. {last}" if note else last, by, old)

    async def referee(self):
        """Before the app is changed for a feature that did not show the expected result: is the app wrong, or the test?"""
        todo = [c for c in self.b["checks"] if c["group"] == "does" and c["status"] == "fail" and not c["evidence"].startswith("Error") and c["id"] in self.played]
        if not todo:
            return
        s = self.step("check", "Getting a second opinion", "A result was not what the plan expected. A model that thinks it through decides if the app or the test is wrong.")
        items = "\n\n".join(f"{i + 1}. {c['text']}\nSteps played: {json.dumps(self.played[c['id']][0])}\n" + "\n".join(self.played[c["id"]][1]) + f"\nVerdict of the test: {c['evidence'][:200]}" for i, c in enumerate(todo))
        ask = REFEREE.format(brief=self.b["brief"]["summary"], items=items)
        text, cut = await self.call(s, "referee", ask, "Decide who is wrong for each item.", schema=REFEREE_SCHEMA, max_tokens=THINK_REFEREE, temperature=0.2)
        if cut or not verdicts(text):      # it thought too long, or gave no usable answer: ask for a short written working instead, with little thinking
            text, _ = await self.call(s, "recheck", ask + SHORT_NOTE, "Decide who is wrong for each item.", schema=REFEREE_SHORT, max_tokens=2000, temperature=0)
        said = verdicts(text)
        n = 0
        for i, c in enumerate(todo):
            x = said.get(i)
            if x and not x["app_is_wrong"]:
                n += 1
                c["status"], c["evidence"], c["by"] = "unsure", "The test was wrong, not the app. " + x["why"], "code"
            elif x:
                c["evidence"] += " Second opinion: " + x["why"]
            elif STUCK not in c["evidence"]:      # no verdict is no reason to change an app that may be right
                c["status"], c["evidence"] = "unsure", "The second opinion could not settle this. " + c["evidence"]
        s["notes"] = [{"text": c["text"] + (": " + said[i]["why"] if i in said else ""), "status": c["status"]} for i, c in enumerate(todo)]
        self.end(s, reason=f"The app is right in {n} of {len(todo)} cases; the test was mistaken." if n else "The app is wrong, so it gets fixed." if said else "No clear verdict, so the app is left as it is.")

    async def edit(self, s, step, task, request, note, look=False):
        """Small edits first; if they do not match the files, the whole app is written again."""
        guide = SKILLS["design"] + guides(self.use(s)) + "\nKeep the look of the app as it is where the task does not touch it.\n" if step in ("change", "change_again", "fix_look") or look else ""
        hard = step in ("fix_hard", "change_again")
        kw = dict(task=task, limits=LIMITS, guide=guide, rules=self.rules_text(), brief=self.brief_text(), files=show(self.files))
        text, cut = await self.call(s, step, EDIT.format(**kw), request, max_tokens=THINK_EDIT if hard else 12000)
        files, ok, missed = apply_edits(self.files, text)
        if hard and cut and not ok:       # it only thought: ask for the same small edits with little thinking
            text, cut = await self.call(s, "fix_code", EDIT.format(**kw), request, max_tokens=12000)
            files, ok, missed = apply_edits(self.files, text)
        if not ok or missed or cut:
            text, cut = await self.call(s, "fix_code" if hard else step, REWRITE.format(**kw, format=FORMAT), request, code=True, max_tokens=24000)
            got = parse_files(text)
            if got and BASE in self.files["styles.css"] and BASE not in got.get("styles.css", BASE):       # written again without the basics
                got["styles.css"] = BASE + "\n" + got["styles.css"]
            files = {**self.files, **got} if got and not cut else files
        if files == self.files:
            return False
        for n in NAMES:
            if files[n] != self.files[n]:
                self._emit({"type": "code", "file": n, "text": files[n], "reset": True})
        self.new_version(files, note)
        return True

    async def check_twice(self):
        if not await self.check():
            return 0
        await self.referee()
        return sum(x["status"] == "fail" for x in self.b["checks"] + self.b["rules"])

    async def fix_loop(self):
        fails = await self.check_twice()
        best = (fails, self.b["version"], self.files, self.snapshot())
        for i in range(MAX_FIXES):
            if not fails:
                break
            bad = [x for x in self.b["checks"] + self.b["rules"] if x["status"] == "fail"]
            look = [x for x in bad if self.kinds.get(x["id"]) in ("colour", "wording", "size") or x["id"] == "w2"]
            code = [x for x in bad if x not in look]
            changed = False
            again = i > 0 or self.hard
            why = "You said the last change was not right, so Glimmer thinks this fix through." if self.hard and i == 0 else "The last fix did not solve it, so Glimmer thinks it through this time."
            for step, items, title, why in (("fix_hard" if again else "fix_code", code, "Fixing how it works", why if again else "Something does not work, so it goes to Glimmer."),
                                            ("fix_hard" if again else "fix_look", look, "Fixing the look or wording", why if again else "This is only about looks or wording, so the quick model does it.")):
                if items:
                    self.tried |= {x["id"] for x in items}
                    s = self.step("fix", title, why)
                    s["notes"] = [{"text": x["text"], "status": "fail"} for x in items]
                    problems = "\n".join(f"- {x['text']}\n  What was seen: {x['evidence']}" for x in items)
                    changed |= await self.edit(s, step, "These checks failed on the finished app. Fix the cause of each one:\n" + problems, "Fix the failed checks listed above.", "Fixed: " + items[0]["text"][:70], look=items is look)
                    self.end(s)
            if not changed:
                break
            fails = await self.check_twice()
            if fails <= best[0]:
                best = (fails, self.b["version"], self.files, self.snapshot())
        if best[1] != self.b["version"]:      # a later fix made things worse: go back to the best one
            self.b["version"], self.files = best[1], best[2]
            for x in self.b["checks"] + self.b["rules"]:
                x.update(best[3].get(x["id"], {}))
            self.save(self.b, self.files, self.b["version"])
        return best[0]

    def earlier(self):
        """What the user asked for before, oldest first, back to the first request that this change is about."""
        asked = [s for s in self.b["steps"] if s["kind"] == "change" and s["notes"]][:-1]
        first = len(asked) - 1
        while first > 0 and asked[first].get("again"):
            first -= 1
        return "\n".join("- " + s["notes"][0]["text"] for s in asked[max(0, first):])

    async def still_wrong(self, s, text):
        """D3: does this change say that the last one did not work? Then the last model gets no second try at the same level."""
        asked = [x for x in self.b["steps"] if x["kind"] == "change" and x["notes"] and x is not s]
        if not asked:
            return False
        last = asked[-1]["notes"][0]["text"]
        tap = Tap(self.client)
        a, ms = await tap.decide(f"Last change the user asked for: {last}\nWhat the user says now: {text}", {"q": AGAIN})
        p = a["q"]["noul"]
        s["again"] = p >= AGAIN_AT
        self.d3(s, "Is the last change still not right?", "Yes, to Glimmer with more thinking" if s["again"] else "No, a new change", p, ms, tap.how, ((AGAIN_AT, "New change"), (1, "Still not right")))
        self.push()
        return s["again"]

    def snapshot(self):
        return {x["id"]: {k: x[k] for k in ("status", "evidence", "by", "fixed")} for x in self.b["checks"] + self.b["rules"]}

    # ---- jobs
    async def run(self, job):
        b = self.b
        b["status"], b["error"], b["queue_position"], b["ended"] = "running", None, None, None
        b["started"] = b["started"] or time.time()
        self.push()
        try:
            async with asyncio.timeout(LIMIT_S):
                if job["do"] == "build":
                    await self.brief()
                    await self.design()
                    await self.write()
                else:
                    self.round += 1
                    if job["do"] == "change":
                        s = self.step("change", "Making your change", "D3 is reading your change.")
                        s["notes"] = [{"text": job["text"]}]
                        self.hard = await self.still_wrong(s, job["text"])
                        done = await self.edit(s, "change_again" if self.hard else "change", "The user asked for a change. Do what they ask, completely. If it conflicts with the plan below, the user's request wins." + (AGAIN_TASK.format(before=self.earlier()) if self.hard else ""),
                                               "App request: " + job["text"], "Change: " + job["text"][:70])
                        self.end(s, "done" if done else "failed", "The model did not change anything." if not done else "You said the last change was not right, so it goes to Glimmer with more thinking." if self.hard else
                                 self.routed(s, "D3 says this is a small change, so Qwen4 makes it.", "D3 says this change needs real programming logic, so it goes to Glimmer."))
                fails = await self.fix_loop()
                for _ in range(3):       # rules that were added while the last check ran
                    if not any(r["status"] == "pending" for r in b["rules"]):
                        break
                    fails = await self.check(only_rules=True) and await self.fix_loop()
            s = self.step("done", "Ready", self.verdict() if not fails else f"{fails} {'check' if fails == 1 else 'checks'} still failing after {MAX_FIXES} tries. This is the best version.")
            self.end(s)
            b["status"] = "issues" if fails else "done"
        except asyncio.CancelledError:
            self.close("stopped", None)
        except TimeoutError:
            self.close("issues" if b["version"] else "failed", "It took longer than 10 minutes, so it stopped.")
        except ModelError as e:
            self.close("issues" if b["version"] else "failed", str(e))
        except Exception as e:
            print("build", b["id"], type(e).__name__, e, flush=True)
            import traceback
            traceback.print_exc()
            self.close("issues" if b["version"] else "failed", "Something went wrong in the engine.")
        b["ended"] = time.time()
        self.push()
        self.save(b, None, None)

    def close(self, status, error):
        for s in self.b["steps"]:
            if s["status"] == "running":
                s["status"], s["ms"] = "stopped" if status == "stopped" else "failed", round((time.time() - s["started"]) * 1000)
        self.b["status"], self.b["error"] = status, error
