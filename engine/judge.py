"""Rules and checks. Code collects the evidence, D3 judges it. Anything code can measure exactly is decided by code."""
import re

from .browser import colour_name

KINDS = {"colour": "The colours used in the design", "size": "How big buttons, text or other parts are",
         "controls": "Which buttons, forms or fields the page has or must not have", "wording": "The words on the page: language, tone, spelling, what it says",
         "untestable": "How popular, fast, secure or successful the app is, or anything else that cannot be seen on the page"}
HOW = {"colour": "The colours on the finished page are listed, then D3 judges them.", "size": "Sizes are measured on the finished page.",
       "controls": "The buttons and fields are listed, then D3 judges them.", "wording": "D3 reads the text on the finished page.",
       "untestable": "This can't be checked on the page, but the model will still be told about it."}
COLOUR = r"\b(red|green|blue|yellow|orange|purple|pink|brown|black|white|gr[ae]y|teal|dark|colou?r(?:s|ed)?)\b"
LANGUAGES = r"\b(english|spanish|french|german|italian|portuguese|dutch|hindi|tamil|japanese|chinese|korean|arabic)\b"
BROKEN, FOLLOWED = 0.42, 0.30      # D3 p(rule broken): at or above BROKEN = broken, below FOLLOWED = followed, between = not sure
IS_RULE, CAN_SEE = 0.80, 0.78       # D3 on a new rule. evals/rule_valid_eval.py
MIXED = 0.20                        # stricter for language rules: a half translated page scores about 0.25
WORKS, WORKS_NOT = 0.60, 0.30      # D3 p(feature works)


async def validate(client, text):
    """One D3 call for a new rule. Returns (kind, None, p, ms) or (None, what is wrong with it, p, ms)."""
    a, ms = await client.decide(f"Rule for a web page: {text}", {
        "rule": {"type": "noul", "instructions": "Is this a design or content requirement that a web page can follow or break?",
                 "criteria": {"false": "No, it is random letters, a greeting, a question, a chat message or an unrelated remark", "true": "Yes, it says what the page must have, avoid or look like"}},
        "see": {"type": "noul", "instructions": "Can someone tell whether this rule is followed just by looking at the page?",
                "criteria": {"false": "No, it depends on speed, memory, security, awards, popularity or opinions of other people", "true": "Yes, it is about the words, colours, sizes or controls on the page"}},
        "kind": {"type": "choice", "instructions": "What must be looked at on the finished page to check this rule?", "criteria": {k: v for k, v in KINDS.items() if k != "untestable"}}})
    rule, see, kind = a["rule"]["noul"], a["see"]["noul"], a["kind"]["choice"]
    if kind == "controls" and re.search(COLOUR, text, re.I):      # "Green buttons" is about colour
        kind = "colour"
    if rule < IS_RULE:
        return None, "This is not a rule for the page. Say what the app must have, avoid or look like.", rule, ms
    if see < CAN_SEE:
        return None, "This can't be checked by looking at the app. Use a rule about words, colours, sizes or buttons.", see, ms
    return kind, None, max(a["kind"]["probabilities"].values()), ms


def hexes(files):
    out = {}
    for t in files.values():
        for h in re.findall(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", t):
            h = h.lower() if len(h) == 6 else "".join(c * 2 for c in h.lower())
            out["#" + h] = colour_name([int(h[i:i + 2], 16) for i in (0, 2, 4)])
    return out


def colours(look, files):
    seen = {}
    for c in sorted(look["colors"], key=lambda c: -c["n"]):
        h = "#%02x%02x%02x" % tuple(c["rgb"])
        seen.setdefault(colour_name(c["rgb"]), (h, c["where"][0]))
    also = {n: h for h, n in hexes(files).items() if n not in seen}
    t = "Colours used on the page: " + ", ".join(f"{n} ({h}, {w})" for n, (h, w) in seen.items())
    return t + (". Used only in other states, such as hover: " + ", ".join(f"{n} ({h})" for n, h in also.items()) if also else "")


def evidence(kind, look, files):
    if kind == "colour":
        return colours(look, files)
    if kind == "size":
        return f"Buttons (width x height in pixels): " + ", ".join(f"{b['label'] or 'unnamed'} {b['size'][0]}x{b['size'][1]}" for b in look["buttons"]) + f". Smallest text: {look['fontMin']:g} px"
    ctl = "Buttons: " + (", ".join(b["label"] or "unnamed" for b in look["buttons"]) or "none") + ". Fields: " + (", ".join(f"{f['label']} ({f['type']})" for f in look["fields"]) or "none")
    if kind == "controls":
        return ctl
    words = [look["text"]] + [f["label"] for f in look["fields"] if f["label"] and f["label"] not in look["text"]]      # only the page's own words: ours would confuse a language rule
    return "\"" + re.sub(r"\s+", " ", " ".join(words))[:1500] + "\""


def measured(rule, look):
    """Rules with a pixel number about buttons or text: (broken, evidence), else None."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:px|pixels?)\b", rule, re.I)
    if not m:
        return None
    n, r = float(m.group(1)), rule.lower()
    most = re.search(r"at most|max|no (?:bigger|larger|more)|smaller than|under|below", r)
    if re.search(r"button|tap|touch|click", r) and look["buttons"]:
        b = (max if most else min)(look["buttons"], key=lambda b: min(b["size"]))
        v = min(b["size"])
        return (v > n if most else v < n), f"{'Largest' if most else 'Smallest'} button: \"{b['label'] or 'unnamed'}\", {b['size'][0]} x {b['size'][1]} px"
    if re.search(r"text|font|letter", r) and not most:
        return look["fontMin"] < n, f"Smallest text: {look['fontMin']:g} px"
    return None


def backdrop(rule, look):
    """'Dark background' and the like can be measured. Returns (broken, evidence), or None for every other rule."""
    m = re.fullmatch(r"(?:(?:use|have|must have|always|with|it needs|needs)\s+)?(?:an?\s+|the\s+)?(dark|black|light|bright|white)\s+(?:page\s+|app\s+)?(?:background|theme|mode|look)[.!]?", rule.strip(), re.I)
    page = [c for c in look["colors"] if {"html background", "body background"} & set(c["where"])]
    if not m or not page:
        return None
    r, g, b = page[-1]["rgb"]
    light, want = (r * 299 + g * 587 + b * 114) / 255000, m[1].lower()
    ok = {"dark": light < 0.35, "black": light < 0.08, "white": light > 0.96}.get(want, light > 0.7)
    return not ok, f"The page background is {colour_name((r, g, b))} (#{r:02x}{g:02x}{b:02x})"


async def judge_rule(client, rule, kind, look, files):
    """Returns (status, evidence, by, p, ms)."""
    if kind == "untestable":
        return "cant_check", HOW[kind], None, None, 0
    m = backdrop(rule, look) or measured(rule, look)
    if m:
        return ("fail" if m[0] else "pass"), m[1], "code", None, 0
    e = evidence(kind, look, files)
    lang = re.search(LANGUAGES, rule, re.I) if kind == "wording" else None
    if lang:
        a, ms = await client.decide("Text of a web page: " + e, {"q": {"type": "choice", "instructions": "Which language is this text written in?",
                                    "criteria": {"asked": f"All of it is in {lang[0].title()}", "other": f"Some or all of it is in another language than {lang[0].title()}"}}})
        p = a["q"]["probabilities"]["other"]
    elif kind == "colour":      # without the hex codes: with them D3 takes teal and purple for blue
        p, ms = await client.yes(f"Rule: {rule}\n" + re.sub(r"\(#\w+, ", "(", re.sub(r" \(#\w+\)", "", e)), "Is the rule broken?", "No, the rule is followed", "Yes, the rule is broken")
    else:
        p, ms = await client.yes(f"Rule set by the user: {rule}\nWhat was measured on the finished page:\n{e}", "Does the finished page break the user's rule?",
                                 "No, the page follows the rule", "Yes, the page breaks the rule")
    return ("fail" if p >= BROKEN else "pass" if p < (MIXED if lang else FOLLOWED) else "unsure"), e, "d3", p, ms


def close(want, nums):
    """The number is there, or a more precise one that rounds to it (220.462 for 220.46244)."""
    places = len(want.partition(".")[2])
    return any(abs(x - float(want)) < 1e-9 or places and round(x, places) == float(want) for x in nums)


def missing(shows, page):
    """Expected texts and numbers that are not on the page. 30 matches 30.00 and $30, not 130."""
    nums = {float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", page)}
    low, out = re.sub(r"\s+", " ", page).lower(), []
    for w in shows:
        n = re.fullmatch(r"\D{0,2}(\d[\d,]*(?:\.\d+)?)\s*%?", w.strip())
        if not (close(n[1].replace(",", ""), nums) if n else re.sub(r"\s+", " ", w).strip().lower() in low):
            out.append(w)
    return out


async def judge_feature(client, text, expect, shows, log):
    """Code looks for the exact numbers and words; D3 judges the rest. Returns (status, by, note, p, ms)."""
    gone = missing(shows, log[-1])
    if gone:
        return "fail", "code", "Not on the page at the end: " + ", ".join(gone), None, 0
    if not shows and all("nothing on the page changed" in l for l in log[1:-1]):
        return "unsure", "code", "Nothing readable changed on the page", None, 0
    state = f"The app must do this: {text}\nExpected at the end: {expect}\nWhat happened when it was tried:\n" + "\n".join(log)
    p, ms = await client.yes(state, "Did the app do what it must do?", "No, the expected result did not appear", "Yes, the expected result appeared on the page")
    # with its numbers and words confirmed by code, D3 only has to not object
    return ("pass" if p >= (WORKS_NOT if shows else WORKS) else "unsure"), "d3", "", p, ms
