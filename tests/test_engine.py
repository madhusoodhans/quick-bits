"""Checks that need no GPU, model or router: .venv/bin/pip install pytest && .venv/bin/python -m pytest -q"""
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from engine.browser import inline  # noqa: E402
from engine.build import savings, verdicts  # noqa: E402
from engine.files import apply_edits, parse_files  # noqa: E402

APP = {"index.html": "<html><head></head><body><p>Hi</p></body></html>", "styles.css": "p { color: red; }\n", "app.js": "let n = 1;\nlet m = 2;\n"}


def test_files_are_read_from_an_answer():
    got = parse_files("=== index.html ===\n<p>Hi</p>\n=== styles.css ===\np { color: red; }\n=== app.js ===\nlet n = 1;\n")
    assert set(got) == {"index.html", "styles.css", "app.js"} and "let n = 1;" in got["app.js"]


def test_an_edit_changes_only_its_lines():
    files, ok, missed = apply_edits(APP, "=== app.js ===\n<<<<<<< SEARCH\nlet n = 1;\n=======\nlet n = 5;\n>>>>>>> REPLACE\n")
    assert ok and not missed and files["app.js"] == "let n = 5;\nlet m = 2;\n" and files["styles.css"] == APP["styles.css"]


def test_an_edit_that_does_not_fit_is_reported():
    files, ok, missed = apply_edits(APP, "=== app.js ===\n<<<<<<< SEARCH\nlet z = 9;\n=======\nlet z = 8;\n>>>>>>> REPLACE\n")
    assert missed and files["app.js"] == APP["app.js"]


@pytest.mark.parametrize("text, want", [
    ('{"items": [{"item": 1, "why": "a", "app_is_wrong": false}]}', {0: False}),
    ('Working {x}\n```json\n{"items": [{"item": 2, "why": "b", "app_is_wrong": true}]}\n```', {1: True}),
    ('{"item": 1, "app_is_wrong": true}', {0: True}),
    ("The app is right.", {}), ('{"items": 3}', {}), ("", {})])
def test_verdicts_are_found_in_any_answer(text, want):
    assert {k: v["app_is_wrong"] for k, v in verdicts(text).items()} == want


def test_the_page_is_self_contained():
    page = inline(APP, phone=True)
    assert "color: red" in page and "let n = 1;" in page and "--safe-bottom" in page


def test_savings_compare_with_glimmer_for_everything():
    r = {"status": "done", "standin": None, "ttft_ms": 100, "tokens_in": 1000, "tokens_out": 1000}
    s = savings([{**r, "model": "qwen4", "ms": 2100, "tok_s": 500}, {**r, "model": "glimmer", "ms": 5100, "tok_s": 200}])
    assert 0 < s["cost_pct"] < 100 and s["baseline_ms"] == 10200


@pytest.mark.parametrize("mode", ["live", "standin"])
def test_router_config(tmp_path, mode):
    out = tmp_path / "c.yaml"
    subprocess.run([sys.executable, ROOT / "router/make_config.py", out], check=True, env={**os.environ, "GLIMMER": mode})
    c = yaml.safe_load(out.read_text())
    routes = {d["name"]: d["modelRefs"][0] for d in c["recipes"][0]["decisions"]}
    assert routes["quick"]["model"] == "qwen4" and all(routes[n]["model"] == "glimmer" for n in ("not-settled", "deep-repair", "repair", "complex-app"))
    assert routes["not-settled"].get("reasoning_effort") == ("high" if mode == "live" else None)
