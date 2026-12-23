#!/bin/bash
# Is every part up, and does a request reach each model through the router? Takes a few seconds.
cd "$(dirname "$0")/.." && exec .venv/bin/python scripts/smoke.py
