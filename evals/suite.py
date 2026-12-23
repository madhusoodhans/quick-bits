"""Builds all 15 examples. python suite.py start | show"""
import json, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from build import api, show
RULES = {"Timer": ["Friendly tone"], "Converter": ["No blue anywhere"], "BMI": ["Must have a reset button"], "Quiz": ["Buttons at least 44 px tall"], "Recipe": ["Everything in Spanish"], "Expenses": ["No blue anywhere"], "Kanban": ["No red"], "Tic tac toe": ["Friendly tone"], "Budget": ["Dark background"]}
F = __file__.rsplit("/", 2)[0] + "/results/suite_ids.json"
if sys.argv[1] == "start":
    json.dump([api("/api/builds", {"prompt": e["prompt"], "rules": RULES.get(e["label"], [])})["id"] for e in api("/api/config")["examples"]], open(F, "w"))
else:
    bs = [api("/api/builds/" + i) for i in json.load(open(F))]
    for b in bs:
        if b["status"] not in ("queued", "running") or "-a" in sys.argv: show(b)
    print("\nwaiting:", sum(b["status"] in ("queued", "running") for b in bs))
