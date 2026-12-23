#!/bin/bash
# Stops Quick Bits: engine, router and models. KEEP_GPU=1 ./down.sh leaves the models loaded, so the next start is quick. Your apps in data/ stay.
cd "$(dirname "$0")" || exit 1
./run.sh stop
VLLM_SR_STACK_NAME=quickbits VLLM_SR_PORT_OFFSET=9000 .venv-sr/bin/vllm-sr stop
[ "${KEEP_GPU:-0}" = 1 ] || deploy/models.sh down
