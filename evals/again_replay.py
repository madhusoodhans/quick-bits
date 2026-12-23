"""One session with three changes, the last a complaint: small change, change with logic, still not right. Which model gets each one? python evals/again_replay.py"""
import json, sys, time, urllib.request as u
A = "http://127.0.0.1:8610/api/builds"
def req(path="", body=None):
    return json.load(u.urlopen(u.Request(A + path, json.dumps(body).encode() if body is not None else None, {"content-type": "application/json"}), timeout=20))
def wait(i):
    while True:
        b = req("/" + i)
        if b["status"] not in ("running", "queued"): return b
        time.sleep(1)
PROMPT, CHANGES = "A unit converter for length, weight and temperature", ("make the theme green", "Add iphone style tab toggles", "No, the length,weight, temperature stuffs in top still dont resemble iphone menu..")
t = time.time(); b = req("", {"prompt": PROMPT, "rules": []}); i = b["id"]; print("session", i, PROMPT); b = wait(i); n = 0
for text in (None, *CHANGES):
    if text: req(f"/{i}/change", {"text": text}); time.sleep(.5); b = wait(i)
    print(f"\n{text or 'first version'}  -> {b['status']} v{b['version']}  ({time.time() - t:.0f} s)")
    for r in b["requests"][n:]: print(f"   {r['op']:13} {r['name']:8} {r['route']:15} {(r['ms'] or 0) / 1000:5.1f} s  {r['tokens_out']:5} tokens  {r['tok_s']} tok/s {r['standin'] or ''}")
    n = len(b["requests"])
print({k: b["savings"][k] for k in ("cost_pct", "time_pct")})
