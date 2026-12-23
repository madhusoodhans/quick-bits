#!/bin/bash
# Starts the demo's vLLM-SR v0.5 stack "quickbits", or applies a changed make_config.py to the running one.
# API 127.0.0.1:17899, dashboard :17700. GLIMMER=standin sends Glimmer's work to Qwen4, for a run with one model.
# ROUTER_CPUS sets its CPU cores. D3 (d3-lite) runs on the CPU inside the router; the first start downloads it (1.7 GB).
set -euo pipefail; cd "$(dirname "$0")"
SR=$PWD/../.venv-sr/bin/vllm-sr; PY=$PWD/../.venv-sr/bin/python; N=$(nproc)
export VLLM_SR_STACK_NAME=quickbits VLLM_SR_PORT_OFFSET=9000 PATH="$PWD/shim:$PATH"
C=quickbits-vllm-sr-router-container; URL=http://127.0.0.1:17899/v1/models
$PY make_config.py config.yaml; "$SR" config validate --config config.yaml >/dev/null; mkdir -p models
if [ "$(docker inspect -f '{{.State.Running}}' $C 2>/dev/null)" = true ]; then
  "$SR" config apply --config config.yaml >/dev/null
else
  "$SR" serve --config config.yaml --platform cpu --image-pull-policy ifnotpresent --replace-active-config
fi
# d3-lite starts one thread for every second core. With fewer cores than threads one answer takes 22 s instead of 0.15 s, so it gets 60% of the cores.
docker update --cpuset-cpus "${ROUTER_CPUS:-$((N * 2 / 5))-$((N - 1))}" $C >/dev/null
for c in quickbits-qwen4 quickbits-glimmer; do docker network connect quickbits-vllm-sr-network $c 2>/dev/null || true; done
for _ in $(seq "${WAIT:-300}"); do curl -sf -m 3 $URL >/dev/null && { echo "router up: $URL"; exit 0; }; sleep 1; done
echo "The router does not answer. See: docker logs --tail 50 $C"; exit 1
