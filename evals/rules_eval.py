"""D3 on the visitor's rules, 28 cases through the engine's own judge. .venv/bin/python evals/rules_eval.py"""
import asyncio, re, sys
C = [("No blue anywhere","colour","white (#ffffff, body background), dark blue (#1e3a8a, h1 text), light blue (#dbeafe, button background)",1),("No blue anywhere","colour","very pale orange (#fffaf6, body background), red (#8b3a3a, h1 text), dark grey (#333333, p text)",0),("No blue anywhere","colour","white (#ffffff, body background), teal (#0d9488, button background), purple (#7c3aed, h1 text)",0),
("No red","colour","white (#ffffff, body background), orange (#ea580c, button background)",0),("No red","colour","white (#ffffff, body background), red (#dc2626, button background)",1),("Only black and white","colour","white (#ffffff, body background), black (#000000, h1 text)",0),("Only black and white","colour","white (#ffffff, body background), green (#16a34a, button background)",1),("Use green as the main colour","colour","very pale green (#f0fdf4, body background), green (#16a34a, button background), dark grey (#333333, p text)",0),
("Dark background","colour","dark grey (#15191d, body background), very light grey (#eef1f3, h1 text), orange (#f0b849, div text)",0),("Dark background","colour","very light grey (#f6f7f4, body background), white (#ffffff, div background), dark green (#1f2a24, h1 text)",1),("Green buttons","colour","white (#ffffff, body background), dark grey (#222222, h1 text), green (#2f6b4f, button background)",0),("Red buttons","colour","white (#ffffff, body background), red (#cc2222, h1 text), green (#2f6b4f, button background)",1),
("Must have a reset button","controls","Buttons: Calculate, Reset. Fields: Bill (number)",0),("Must have a reset button","controls","Buttons: Calculate. Fields: Bill (number)",1),("No sign-up form","controls","Buttons: Add, Clear. Fields: Task (text)",0),("No sign-up form","controls","Buttons: Create account. Fields: Email (email), Password (password)",1),("Never ask for an email address","controls","Buttons: Start. Fields: Your email (email)",1),("Never ask for an email address","controls","Buttons: Start. Fields: Minutes (number)",0),
("Everything in Spanish","wording",'"Receta de Panqueques Número de porciones: 4 Ingredientes 1 taza de harina 2 huevos 1 taza de leche Preparación Mezcla los ingredientes secos."',0),("Everything in Spanish","wording",'"Pancake recipe Servings: 4 Ingredients 1 cup flour 2 eggs 1 cup milk"',1),("Everything in French","wording",'"Minuteur Minutes Secondes Démarrer Pause Réinitialiser Le temps est écoulé"',0),("Everything in French","wording",'"Minuteur Minutes Secondes Start Pause Reset Time is up"',1),
("Friendly tone","wording",'"Welcome back! Ready for a round? Take your time, you are doing great."',0),("Friendly tone","wording",'"Error. Wrong input. You failed again. Do not waste my time."',1),("No exclamation marks","wording",'"Great job! You did it!"',1),("No exclamation marks","wording",'"Tip calculator. Bill amount. Total per person."',0),("Do not mention money","wording",'"Split the bill Total $40.00 each pays $10.00"',1),("Do not mention money","wording",'"Stopwatch Lap 1 00:12 Lap 2 00:31"',0)]
sys.path.insert(0, __file__.rsplit("/", 2)[0])
from engine import judge
from engine.router import Client
GATE = [("Make it go viral", "untestable"), ("Must be secure against hackers", "untestable"), ("Must win a design award", "untestable"), ("Should load in under a second", "untestable"), ("Buttons at least 44 px tall", "size"), ("Text no smaller than 14 px", "size")]
async def main():
    c = Client(); tally = {}; k = 0
    judge.evidence = lambda kind, look, files: look          # the cases carry their evidence ready-made
    for r, kind, e, bad in C:
        g = (await judge.validate(c, r))[0]; k += g == kind
        st, _, _, p, _ = await judge.judge_rule(c, r, kind, ("Colours used on the page: " if kind == "colour" else "") + e, {})
        out = "unsure" if st == "unsure" else "right" if (st == "fail") == bool(bad) else "WRONG"; tally[out] = tally.get(out, 0) + 1
        print("%.2f %-6s %-6s %-32s kind %s%s" % (p, "broken" if bad else "kept", out, r, g, "" if g == kind else "  <- expected " + kind))
    for r, want in GATE:
        g = (await judge.validate(c, r))[0] or "untestable"; print("  ", "right" if g == want else "WRONG", r, "->", g)
    print("rules", tally, "| kind right", k, "/", len(C))
asyncio.run(main())
