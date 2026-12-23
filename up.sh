#!/bin/bash
# Starts Quick Bits: the models, the router, then the engine with the UI. Safe to run again: what is up is left alone.
# GLIMMER=standin ./up.sh runs with Qwen4 only. Stop everything with ./down.sh.
set -euo pipefail; cd "$(dirname "$0")"
[ -x .venv/bin/uvicorn ] && [ -x .venv-sr/bin/vllm-sr ] && [ -f web/index.html ] || { echo "Run ./install.sh first."; exit 1; }
if [ "${GLIMMER:-live}" = standin ]; then deploy/models.sh up qwen; else deploy/models.sh up; fi
router/up.sh
echo "waiting for the models (the first start takes 5 to 10 minutes)"; deploy/models.sh wait
./run.sh
scripts/smoke.sh
