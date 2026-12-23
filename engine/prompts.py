"""Every prompt the engine sends. The user message is just the request, because the router's D3 reads it to route. Where the route does not depend
on it, it is a short fixed line: the router then has its answer ready instead of reading for up to two seconds."""
from pathlib import Path

FORMAT = """Reply with the complete code of all three files and nothing else. Each file starts with its marker line, then its code:
=== index.html ===
<!DOCTYPE html>
(the rest of the page)
=== styles.css ===
(all the styles)
=== app.js ===
(all the code)
=== end ===
No code fences and no comments about the answer."""

LIMITS = """Technical limits:
- Plain HTML, CSS and JavaScript. No libraries, no CDN, no web fonts, no images from the internet, no fetch.
- localStorage, cookies, popups and other pages are not available. Keep data in memory.
- index.html links styles.css and app.js. Give every button and field a visible text label or an aria-label.
- app.js is a classic script at the end of the body. No inline event handlers needed."""

SKILLS = {p.stem: p.read_text() for p in (Path(__file__).parent / "skills").glob("*.md")}
# Guides for one kind of screen. Planning picks up to three per app. The first line of a file is "title | when it fits".
GUIDES = {}
for _p in sorted((Path(__file__).parent / "skills" / "pick").glob("*.md")):
    _head, _text = _p.read_text().split("\n", 1)
    _title, _when = _head.split(" | ")
    GUIDES[_p.stem] = {"title": _title, "when": _when, "text": _text.strip()}


def guides(names):
    """The picked guides as prompt text."""
    return "\n".join(f"{GUIDES[n]['title']}:\n{GUIDES[n]['text']}" for n in names if n in GUIDES)


BRIEF = """You plan very small iPhone apps, each made as one web page. Read the request and answer in JSON.
name: 1-4 words. summary: one sentence. features: 2-6 short phrases, only what the request needs.
must_do: 2-4 things a person could try in the finished app within a minute and see working, each one sentence that names the action
and the visible result, for example "Entering a bill of 100 and a 20 percent tip shows a total of 120". Use exact numbers where you can and make
sure they are right. Each one must be possible in at most 8 clicks or entries. It must be possible in this app: do not ask to win against an opponent that never loses, or to play a whole game against the computer, whose moves you cannot know. Avoid anything random, anything that takes over a minute, sound, and anything that cannot be seen as text on the page.
skills: the 1-3 design guides that fit this app best, the most important first:
{guides}
Follow the user's rules if there are any. Do not add logins, saving to a server or other pages."""
BRIEF = BRIEF.replace("{guides}", "\n".join(f"- {k}: {g['when']}" for k, g in GUIDES.items()))

ROLES = ("background", "surface", "text", "muted", "border", "accent", "on-accent", "soft")
# name: what it looks like and suits, then the eight colours in the order of ROLES. evals/palette_eval.py checks the contrast.
PALETTES = {
    "forest": ("green on off-white: money, nature, health, habits", "#f5f7f3 #ffffff #1d2a23 #5a6b61 #d9e0d8 #2f6b4f #ffffff #e4efe8"),
    "clay": ("terracotta on warm cream: food, craft, home", "#fbf6ef #ffffff #2e2620 #75675a #e8ddd0 #a8481f #ffffff #f7e6dc"),
    "ocean": ("blue on cool white: tools, work, weather, converters", "#f3f6fa #ffffff #1c2733 #5b6878 #d8e0ea #1f5f99 #ffffff #e2ecf6"),
    "berry": ("raspberry on pale rose: people, love, parties", "#fcf5f6 #ffffff #331f25 #7a5f67 #ecd9de #a83250 #ffffff #f8e3e9"),
    "ink": ("black on light grey: writing, plain tools, black and white", "#f4f4f2 #ffffff #1c1c1c #636363 #dcdcd8 #1c1c1c #ffffff #ebebe8"),
    "amber night": ("amber on near-black: timers, music, focus", "#14181c #1e2429 #eef1f3 #a3afb9 #333c44 #f0b849 #1a1405 #3a3120"),
    "lagoon": ("teal on pale aqua: calm, health, water, travel", "#f1f7f7 #ffffff #17302f #56706e #d3e3e2 #0f6f68 #ffffff #dcefed"),
    "honey": ("golden brown on cream: baking, autumn, school", "#fbf8ec #ffffff #2f2a16 #716945 #e8e0c4 #855f08 #ffffff #f6ecca"),
    "arcade": ("bright green on deep navy: games, space, scores", "#0f1524 #1a2236 #edf1fa #9eabc6 #2f3a55 #5fd38d #08210f #1d3a35"),
    "plum": ("soft plum on warm white: reading, beauty, reflection", "#f9f6f8 #ffffff #2c2230 #6e6073 #e4dae6 #74407f #ffffff #f0e4f2"),
    "felt": ("cream on dark green: cards, chess, board games", "#16352a #1f4638 #f4f1e4 #b3c8bc #35614f #f0d58a #22300f #2c5747"),
    "tomato": ("red on white: sport, urgency, energy", "#faf6f4 #ffffff #2b1f1c #75635e #ead9d3 #b3331f #ffffff #fbe4de"),
    "slate": ("orange on dark slate: dashboards, engineering", "#1a1f26 #242b34 #edf0f4 #a5b0bd #3a4450 #ff9a5c #2a1204 #40342f"),
    "sand": ("olive on sand: planning, outdoors, budgets", "#f6f3ea #fffefa #2a2a1e #6a6951 #dfdac6 #5d6420 #ffffff #ebecd4"),
}
RADII = {"sharp": "8px", "soft": "14px", "round": "22px"}


def tokens(palette, shape):
    """The design's fixed values as CSS, so the look does not depend on the model remembering hex codes."""
    c = dict(zip(ROLES, PALETTES[palette][1].split()))
    return ":root {\n  " + "\n  ".join(f"--{k}: {v};" for k, v in c.items()) + f"\n  --radius: {RADII[shape]};\n  --shadow: 0 1px 2px rgb(0 0 0 / .06), 0 6px 20px rgb(0 0 0 / .06);\n}}"


# The engine puts this at the top of every styles.css. A model that has to copy it sometimes loses a line.
BASE = """/* iPhone basics */
:root { --font: -apple-system, system-ui, 'Segoe UI', Roboto, sans-serif; --safe-bottom: env(safe-area-inset-bottom, 0px); }
html { -webkit-text-size-adjust: 100%; background: var(--background); }
body { margin: 0; min-height: 100dvh; background: var(--background); color: var(--text); font: 17px/1.35 var(--font); -webkit-font-smoothing: antialiased; }
*, *::before, *::after { box-sizing: border-box; }
input, select, textarea, button { font: inherit; color: inherit; min-width: 0; }
button, a, label, input, select, [role=button] { touch-action: manipulation; -webkit-tap-highlight-color: transparent; }
button { -webkit-user-select: none; user-select: none; }
button * { pointer-events: none; }
::placeholder { color: var(--muted); opacity: .65; }
[hidden] { display: none !important; }
"""


DESIGN = """You are the designer of a very small iPhone app. It is one web page on a screen of 402 by 812 points, used with one thumb. Decide how it looks before anyone writes code. Answer in JSON, short and concrete.
palette: the one that suits this subject best. Do not take the first that works, and never one that breaks a rule of the user.
{palettes}
shape: sharp, soft or round corners, whichever fits the mood.
layout: at most 40 words: what is on the first screen from top to bottom, what is fixed at the bottom, and what scrolls.
focus: at most 20 words: the one element that is largest, and what it shows.
components: 3-6 parts of the screen in order from the top, each "name: what it holds" in at most 15 words.
details: 2-4 small touches that make this app feel finished, such as a progress ring, a highlighted row or a gentle transition. Each at most 15 words, and simple to build with plain CSS or SVG.
empty: at most 20 words: what the app shows before it is used, next to the controls that start it. Those are always in view.

{skill}
{guides}
The app:
{brief}
{rules}"""

DESIGN_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["palette", "shape", "layout", "focus", "components", "details", "empty"], "properties": {
    "palette": {"enum": list(PALETTES)}, "shape": {"enum": list(RADII)}, "layout": {"type": "string", "maxLength": 500}, "focus": {"type": "string", "maxLength": 260},
    "components": {"type": "array", "minItems": 3, "maxItems": 6, "items": {"type": "string", "maxLength": 220}},
    "details": {"type": "array", "minItems": 2, "maxItems": 4, "items": {"type": "string", "maxLength": 220}}, "empty": {"type": "string", "maxLength": 260}}}


WRITE = """You write small, polished iPhone apps that work the first time. Each is one web page that looks and feels like an app from the App Store, not like a website.
{limits}
Use real wording for this app, no placeholder text. Think of the edge cases: empty input, zero, negative numbers.

{code}
{skill}
{polish}
{guides}
The design, decided for this app. Follow it:
{design}
These basics are already at the top of styles.css. Do not write them again:
{base}
Start your styles.css with exactly this block and use its variables for every colour, corner and shadow. If the request or a rule asks for other colours, change the values here:
{tokens}

The plan:
{brief}
{rules}
{format}"""

RULES = """
Rules set by the user. They come before every other instruction and apply to every state of the app:
{rules}
"""

TEST = """You test a small iPhone app, made as a web page, by using it. Write a test for each numbered item below, as JSON.
Each test has steps. A step is {"do": ..., "target": ..., "value": ...}; leave out target or value when the action does not need it:
- click: target is a Playwright selector
- type: target is a selector, value is the text to enter; for a slider, value is the number to set it to
- choose: a <select>, value is the option label
- press: value is a key such as Enter or ArrowLeft
- drag: target is dragged onto the element selected by value
- wait: value is milliseconds, at most 120000. Time only passes during a wait, exactly as long as you say, so waiting costs nothing
Inside selectors use single quotes only. Use selectors that really exist in the code below: ids first, then text=Label. When an item names a card, row or task, select it by its words,
for example .card:has-text('Buy milk') or li:has-text('Buy milk') button.delete, never by position. Elements created by app.js can be used too. Every test starts from a freshly opened page.
Write exactly one test per item. Before pressing a form's button, fill in every field and tick every box it needs. Keep tests short, 1-10 steps, and end once the result should be visible as text on the page.
expect: what the page should show at the end, in one short sentence, worked out from the item and not from the code.
shows: 1-3 short texts or numbers that must be readable on the page at the end if the item works, for example ["120", "Alice"]. Work them out from the item, never copy
them from the code. For a number give only the number. List numbering, colours and icons are not readable text. If the result cannot be seen as text, use an empty list.

Items to test:
{items}

{retry}{files}"""

RETRY = """These tests were already played and did not show the expected result. Work out from the code whether the test itself was wrong: wrong element, missing
step, wrong order, too short a wait. If so, correct it. If the test was right and the app is wrong, return the same steps again. Never change what is expected of the app.
If the item itself is mistaken (wrong arithmetic, or impossible in this kind of app), return an empty steps list for it.
{played}

"""

REFEREE = """A small web app was tried out and some results differ from what the plan expected. The plan was written quickly and may contain mistakes,
and so may the test. For each item decide who is wrong. Work out the right result yourself before you look at what the app showed. Keep it short: a few lines of working for each item, no second round of checking, then answer.
If a control could not be used: the app is wrong when a person has no way to reach it, the test is wrong when it skipped a step that shows it or the control is rightly switched off.
app_is_wrong: true only if a person using the app like this would see a wrong result or a feature that does not work.
why: one short plain sentence a visitor can follow, with the right result.
The final answer is only this JSON, with one entry per item and nothing before or after it: {{"items": [{{"item": 1, "why": "...", "app_is_wrong": false}}]}}

The app: {brief}

{items}"""

REFEREE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"], "properties": {"items": {"type": "array", "maxItems": 4, "items": {
    "type": "object", "additionalProperties": False, "required": ["item", "why", "app_is_wrong"], "properties": {
        "item": {"type": "integer"}, "why": {"type": "string", "maxLength": 200}, "app_is_wrong": {"type": "boolean"}}}}}}

# The same question without thinking first: the working is part of the answer, so it cannot run on.
REFEREE_SHORT = {"type": "object", "additionalProperties": False, "required": ["items"], "properties": {"items": {"type": "array", "maxItems": 4, "items": {
    "type": "object", "additionalProperties": False, "required": ["item", "working", "why", "app_is_wrong"], "properties": {
        "item": {"type": "integer"}, "working": {"type": "string", "maxLength": 600}, "why": {"type": "string", "maxLength": 200}, "app_is_wrong": {"type": "boolean"}}}}}}
SHORT_NOTE = "\n\nEach entry also starts with \"working\", before why: at most 80 words. What each step should do in a right app, what was seen after it, and the first step where they differ."

EDIT = """You change a small iPhone app, made as a web page. {task}
{limits}
{guide}{rules}
Reply only with edits. For each file you change, write its marker line, then one or more edit blocks:
=== app.js ===
<<<<<<< SEARCH
lines copied exactly from the current file
=======
the new lines
>>>>>>> REPLACE
SEARCH text must match the current file exactly and appear only once in it. Keep edits as small as possible and leave everything else alone. No code fences, no explanations.

The app:
{brief}

Current files:
{files}"""

REWRITE = """You change a small iPhone app, made as a web page. {task}
Everything else stays exactly as it is: the look, the layout, the wording, the ids and the variables in styles.css. Write out all three files in full.
{limits}
{guide}{rules}
The app:
{brief}

Current files:
{files}

{format}"""

BRIEF_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["name", "summary", "features", "must_do", "skills"], "properties": {
    "name": {"type": "string", "maxLength": 40}, "summary": {"type": "string", "maxLength": 200},
    "features": {"type": "array", "minItems": 1, "maxItems": 6, "items": {"type": "string", "maxLength": 80}},
    "must_do": {"type": "array", "minItems": 2, "maxItems": 4, "items": {"type": "string", "maxLength": 200}},
    "skills": {"type": "array", "minItems": 1, "maxItems": 3, "items": {"enum": list(GUIDES)}}}}
STEP = {"type": "object", "additionalProperties": False, "required": ["do"], "properties": {
    "do": {"enum": ["click", "type", "choose", "press", "drag", "wait"]}, "target": {"type": "string", "maxLength": 160}, "value": {"type": ["string", "integer"], "maxLength": 160}}}
TEST_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["tests"], "properties": {"tests": {"type": "array", "maxItems": 4, "items": {
    "type": "object", "additionalProperties": False, "required": ["item", "steps", "expect", "shows"], "properties": {
        "item": {"type": "integer"}, "steps": {"type": "array", "maxItems": 24, "items": STEP}, "expect": {"type": "string", "maxLength": 200},
        "shows": {"type": "array", "maxItems": 3, "items": {"type": "string", "maxLength": 60}}}}}}}
