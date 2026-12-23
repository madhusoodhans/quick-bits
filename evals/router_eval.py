"""Does D3 send the right apps to Glimmer? python router_eval.py  (about 40 s; one short call per prompt)"""
import concurrent.futures as cf, json, sys, time, urllib.request as u
R = "http://127.0.0.1:17899"
SIMPLE = ["A countdown timer with start, pause and reset", "Tip calculator", "Convert kilometres to miles and back", "A to-do list where I can tick things off",
 "Show a random motivational quote when I press a button", "Stopwatch with laps", "BMI calculator", "A page that shows how many days are left until my birthday",
 "Colour picker that shows the hex code", "Water intake counter with a button for each glass", "Age calculator", "A simple note pad that counts words",
 "Flip a coin", "Dice roller with two dice", "Recipe card for pancakes with a servings slider", "Percentage calculator"]
COMPLEX = ["Kanban board with drag and drop between columns", "Memory matching card game with levels and best score", "Expense splitter that works out who owes whom with the fewest payments",
 "Snake game", "Weekly budget planner with a pie chart and category limits", "Sudoku with hints and a solver", "Tetris", "Drawing app with brushes, layers and undo",
 "Tic tac toe against a computer that never loses", "Minesweeper", "Habit tracker with streaks, a monthly heat map and weekly statistics", "Piano that records and plays back tunes",
 "Pathfinding visualiser where I draw walls on a grid", "Spreadsheet with formulas", "Flashcards with spaced repetition scheduling", "Pomodoro planner with tasks, sessions, a chart of focus time and settings"]
def d3(state, qs):
    r = u.urlopen(u.Request(R + "/v1/systemone", json.dumps({"model": "quickbits/decide", "state": state, "questions": qs}).encode(), {"content-type": "application/json"}), timeout=60)
    return json.load(r)
def chat(text, step):
    b = {"model": "quickbits/build", "messages": [{"role": "system", "content": "Reply with OK."}, {"role": "user", "content": text}], "max_tokens": 5, "metadata": {"op_step": step}}
    t = time.time(); r = u.urlopen(u.Request(R + "/v1/chat/completions", json.dumps(b).encode(), {"content-type": "application/json", "x-vsr-debug": "true"}), timeout=90)
    j = json.load(r); return {k.lower(): v for k, v in r.headers.items() if k.lower().startswith("x-vsr")}, j, time.time() - t
if __name__ == "__main__":
    h, j, t = chat("App request: Snake game", "write"); print(json.dumps(h, indent=1)[:2500]); print(j.get("model"), round(t, 2), "s")
    for s in ("brief", "fix_look", "fix_code"):
        h, j, t = chat("Something about a snake game", s); print(s, "->", h.get("x-vsr-selected-decision"), h.get("x-vsr-selected-model"), round(t, 2))
    Q = {"q": {"type": "noul", "instructions": "Does this web app need complex programming logic?", "criteria": {"false": "No: a form, a list, a converter, a timer or a display with a few lines of logic", "true": "Yes: drag and drop, a game with rules, an algorithm, charts, or many linked pieces of state"}}}
    t = time.time(); out = []
    for g, L in ((0, SIMPLE), (1, COMPLEX)):
        for s in L: out.append((d3("App request: " + s, Q)["answers"]["q"]["noul"], g, s))
    print("%.2f s per answer" % ((time.time() - t) / len(out)))
    for p, g, s in sorted(out): print("%.3f %s %s" % (p, "COMPLEX" if g else "simple ", s))
