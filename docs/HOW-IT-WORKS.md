# How it works

## One build

1. **Plan** (Qwen4): a name, the features, and up to a handful of things the app must do. It also picks one to three design guides from `engine/skills/pick/`.
2. **Design** (Qwen4): palette, shape, layout and finishing touches, before any code.
3. **Write** (Qwen4 or Glimmer): three files, `index.html`, `styles.css` and `app.js`. No frameworks and no network. The engine itself writes the basic styles, so a model cannot break them.
4. **Check**: the app opens in a hidden Chromium at iPhone size. Code checks for errors and for anything that sticks out of the screen. Qwen4 plans a short test for each feature, the browser plays it, and D3 judges what was seen.
5. **Second opinion** (Glimmer, thinking hard): when a test fails, is the app wrong or the test? Tests are often wrong, and this avoids fixing apps that work.
6. **Fix**: small edits to the files, at most three rounds. If a fix makes things worse, the best version is kept.

A follow-up change or a new rule on a finished app goes through steps 4 to 6 again.

## The routes

The engine sends every request to the model name `quickbits/build` with one label, `op_step`. The router (`router/make_config.py`) does the rest:

| Route | When | Goes to |
|---|---|---|
| `second-opinion` | App and test disagree | Glimmer, high thinking |
| `not-settled` | You say that the last change is still not right | Glimmer, high thinking |
| `deep-repair` | A fix already failed | Glimmer, high thinking |
| `repair` | Something does not work | Glimmer, low thinking |
| `complex-app` | Writing or changing code, and D3 says it needs real logic (score 0.06 or more) | Glimmer, low thinking |
| `quick` | Everything else | Qwen4, no thinking |

Glimmer always thinks; low takes under a second. Once a request is escalated, no fix in that round goes back to Qwen4.

## What D3 decides

D3 answers questions with a probability instead of text. It runs on the CPU inside the router.

- Does this app or change need complex programming logic? This picks the model that writes.
- Is the user saying that the last change is still not right? Asked once for each change after the first.
- Did this feature work, given what the page showed before and after?
- Does the page break this rule? Things code can measure, such as colours, sizes and dark backgrounds, are measured instead.

When D3 is torn, the check is shown as "not confirmed" rather than guessed.

## Measured on one MI300X, December 2026

| | |
|---|---|
| Qwen4 writing | about 490 tokens/s |
| Glimmer writing | 200 to 300 tokens/s |
| 15 example apps | All 15 finished with nothing failing, from a fresh clone. Each took 14 to 83 s, 11 of them under 32 s |
| One session with three changes | 54 to 57% lower cost and 20 to 25% less time than Glimmer for everything (estimates, two runs) |
| D3 on "is it still not right?" | 27 of 28 sample messages (`evals/again_eval.py`) |

Cost uses the public list prices in `engine/router.py`, in USD per million tokens: Qwen4 0.02 in and 0.15 out, Glimmer 0.30 in and 1.20 out.

## The code

| Folder | Holds |
|---|---|
| `engine/` | `build.py` the steps above, `prompts.py` and `skills/` what the models are told, `browser.py` the hidden browser, `judge.py` D3's judging, `router.py` calls to the router, `app.py` the web server ([API](API.md)) |
| `router/` | `make_config.py` the routes, `up.sh` start or update the router |
| `deploy/` | `models.sh` both model servers, and the pinned versions |
| `ui/` | The screen: React, Vite and Arc UI components |
| `tests/` | Quick checks without a GPU |
| `evals/` | Checks against the running demo |

## Working on it

```bash
.venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m pytest -q   # no GPU needed
cd ui && npm run dev                 # the UI on :5188 with live reload, using the running engine
cd ui && npm run build               # into web/
router/up.sh                         # apply a changed make_config.py
./run.sh                             # restart the engine
```

With the demo running, and nobody using it:

```bash
.venv/bin/python evals/suite.py start    # build all 15 examples, then: evals/suite.py show
.venv/bin/python evals/again_replay.py   # a session that ends in a complaint
.venv/bin/python evals/router_eval.py    # which prompts go to which model
.venv/bin/python evals/ui_session.py /tmp/shot   # the screen, clicked through
```
