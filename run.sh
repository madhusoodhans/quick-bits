#!/bin/bash
# Starts the engine and the UI on http://127.0.0.1:8610, or restarts them. ./run.sh stop ends them. The router must be up (router/up.sh).
cd "$(dirname "$0")" || exit 1; mkdir -p logs data; P=data/engine.pid
alive() { [ -f $P ] && kill -0 "$(cat $P)" 2>/dev/null && grep -q engine.app "/proc/$(cat $P)/cmdline"; }
if alive; then kill "$(cat $P)"; for _ in $(seq 40); do alive || break; sleep .25; done; fi
[ "${1:-}" = stop ] && { echo "engine stopped"; exit; }
nohup .venv/bin/uvicorn engine.app:app --host 127.0.0.1 --port 8610 --log-level warning --timeout-graceful-shutdown 2 >> logs/engine.log 2>&1 &
echo $! > $P
for _ in $(seq 60); do curl -sf localhost:8610/api/config >/dev/null && { echo "up: http://127.0.0.1:8610"; exit; }; sleep .25; done
echo "The engine did not start:"; tail -20 logs/engine.log; exit 1
