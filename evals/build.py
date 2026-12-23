"""python build.py "prompt" [rule ...]: runs one build and prints what happened."""
import json, sys, time, urllib.request as u
B = "http://127.0.0.1:8610"
def api(path, body=None):
    return json.load(u.urlopen(u.Request(B + path, json.dumps(body).encode() if body is not None else None, {"content-type": "application/json"}), timeout=30))
def wait(b, limit=600):
    t = time.time()
    while b["status"] in ("queued", "running") and time.time() - t < limit:
        time.sleep(.5); b = api("/api/builds/" + b["id"])
    return b
def show(b):
    t = b["totals"]
    print(f"\n## {b['prompt']} -> {b['status']} {t['ms']/1000:.1f}s v{b['version']} ${t['cost_usd']:.5f} tok {t['tokens_in']}/{t['tokens_out']} d3 {t['d3_questions']} {b['error'] or ''} [{b['id']}]")
    for s in b["steps"]:
        c = s["call"]; print(f"  {s['kind']:6} {(s['ms'] or 0)/1000:5.1f}s {(c['model']+'/'+c['route']+' '+str(c['tokens_out'])+'tok') if c else '':34} {s['reason'][:150]}")
    for x in b["checks"] + b["rules"]: print(f"    {x['status']:6}{'(fixed) ' if x['fixed'] else ''} {x['text'][:110]} | {x['evidence'][:170]}")
if __name__ == "__main__":
    show(wait(api("/api/builds", {"prompt": sys.argv[1], "rules": sys.argv[2:]})))
