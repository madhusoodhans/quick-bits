"""Is text readable in every palette? WCAG contrast, no model needed. .venv/bin/python evals/palette_eval.py"""
import sys
sys.path.insert(0, __file__.rsplit("/", 2)[0])
from engine.prompts import PALETTES, ROLES
def lum(h): return sum(w * (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for w, c in zip((.2126, .7152, .0722), (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))))
def ratio(a, b): x, y = sorted((lum(a), lum(b))); return (y + .05) / (x + .05)
bad = 0
for n, (_, v) in PALETTES.items():
    c = dict(zip(ROLES, v.split()))
    for a, b, need in (("text", "background", 7), ("text", "surface", 7), ("text", "soft", 7), ("muted", "background", 4.5), ("muted", "surface", 4.5), ("on-accent", "accent", 4.5), ("accent", "surface", 4.5), ("accent", "background", 4.5), ("accent", "soft", 4.5)):
        if ratio(c[a], c[b]) < need: bad += 1; print(n, a, "on", b, round(ratio(c[a], c[b]), 2), "needs", need)
print(len(PALETTES), "palettes,", bad, "problems")
