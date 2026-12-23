#!/usr/bin/env bash
# Quick Bits installer for a Linux host with ROCm, Docker and one AMD MI300X. Safe to run again: finished steps are skipped.
#
#   ./install.sh --check      only report what is missing (nothing is created or changed)
#   ./install.sh              Python environments, hidden browser, UI build
#   ./install.sh --images     also pull the Docker images (about 82 GB)
#   ./install.sh --models     also download the models (about 118 GB) into $HF_HOME
#
# Environment: HF_HOME (model folder, default ~/.cache/huggingface; use the same value for ./up.sh), PYTHON (default python3, 3.12 or newer),
#              HF_TOKEN (only if Hugging Face limits you; all models are public)
set -euo pipefail; cd "$(dirname "$0")"
CHECK=0; IMAGES=0; MODELS=0
for a in "$@"; do case "$a" in
  --check) CHECK=1;; --images) IMAGES=1;; --models) MODELS=1;;
  -h|--help) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit;;
  *) echo "unknown option: $a (try --help)"; exit 2;;
esac; done
HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}; PYTHON=${PYTHON:-python3}; BAD=0
ok() { echo "  ok    $*"; }
warn() { echo "  warn  $*"; }
todo() { echo "  todo  $*"; }
bad() { echo "  FAIL  $1"; echo "        fix: $2"; BAD=$((BAD + 1)); }
have() { command -v "$1" >/dev/null 2>&1; }
free_gb() { local d=$1; while [ ! -d "$d" ]; do d=$(dirname "$d"); done; df -Pk "$d" | awk 'NR == 2 {printf "%d", $4 / 1048576}'; }
snap() { echo "$HF_HOME/hub/models--${1//\//--}/snapshots/$2"; }

echo "Needs"
for t in git curl; do have $t && ok $t || bad "$t is missing" "sudo apt-get install -y $t"; done
if have "$PYTHON" && "$PYTHON" -c 'import sys, venv, ensurepip; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then ok "$("$PYTHON" --version)"
else bad "Python 3.12 or newer with venv is missing" "sudo apt-get install -y python3.12 python3.12-venv, then PYTHON=python3.12 ./install.sh"; fi
if have npm && [ "$(node -p 'process.versions.node.split(".")[0]')" -ge 18 ]; then ok "Node $(node -v)"; else bad "Node 18 or newer is missing" "install Node 20 LTS from https://nodejs.org"; fi
if have docker && docker info >/dev/null 2>&1; then ok "Docker $(docker version -f '{{.Server.Version}}')"; else bad "Docker is missing, or this user may not use it" "https://docs.docker.com/engine/install, then: sudo usermod -aG docker \$USER, and log in again"; fi
if [ -e /dev/kfd ] && [ -d /dev/dri ]; then ok "AMD GPU driver (/dev/kfd, /dev/dri)"; else bad "no AMD GPU driver" "https://rocm.docs.amd.com/projects/install-on-linux/en/latest/"; fi
V=$(cat /sys/class/drm/card*/device/mem_info_vram_total 2>/dev/null | sort -n | tail -1); V=$((${V:-0} / 1073741824))
[ "$V" -ge 180 ] && ok "GPU memory $V GiB" || warn "GPU memory $V GiB: both models together use about 146 GiB of an MI300X (191 GiB). GLIMMER=standin runs with Qwen4 only"
R=$(awk '/MemTotal/ {printf "%d", $2 / 1048576}' /proc/meminfo); [ "$R" -ge 90 ] && ok "RAM $R GB" || warn "RAM $R GB: 96 GB or more is recommended"
[ "$(nproc)" -ge 16 ] && ok "$(nproc) CPU cores" || warn "$(nproc) CPU cores: D3 runs on the CPU, 16 or more are recommended"
need=5; [ $IMAGES = 0 ] || need=$((need + 100)); G=$(free_gb .); [ "$G" -ge $need ] && ok "$G GB free here" || warn "$G GB free here, this run may need $need GB"
missing=0; while read -r repo rev gb; do case $repo in ''|\#*) continue;; esac; [ -d "$(snap "$repo" "$rev")" ] || missing=$((missing + gb)); done < deploy/models.lock
G=$(free_gb "$HF_HOME"); [ $MODELS = 0 ] || [ "$G" -ge $((missing + 5)) ] || bad "$G GB free in $HF_HOME, the models still need $missing GB" "set HF_HOME to a folder on a larger disk"
if [ $BAD -gt 0 ]; then echo "$BAD thing(s) to fix first."; [ $CHECK = 1 ] || exit 1; fi

echo "Python"
if [ $CHECK = 1 ]; then for d in .venv .venv-sr; do [ -d $d ] && ok $d || todo $d; done; else
  [ -d .venv ] || "$PYTHON" -m venv .venv
  .venv/bin/pip install -q --disable-pip-version-check -r requirements.txt; ok "engine (.venv)"
  [ -d .venv-sr ] || "$PYTHON" -m venv .venv-sr         # the vllm-sr tool pins other versions of the same packages
  .venv-sr/bin/pip install -q --disable-pip-version-check --require-hashes -r requirements-sr.lock; ok "vLLM-SR 0.5.0 (.venv-sr)"
  .venv/bin/playwright install chromium >/dev/null
  if .venv/bin/python -c 'from playwright.sync_api import sync_playwright as s
with s() as p: p.chromium.launch().close()' 2>/dev/null; then ok "hidden browser for the checks"
  else bad "Chromium was downloaded but does not start" "sudo .venv/bin/playwright install-deps chromium, then run this again"; fi
fi

echo "UI"
if [ $CHECK = 1 ]; then [ -f web/index.html ] && ok "built (web/)" || todo "build web/"; else
  mkdir -p logs; (cd ui && npm ci --no-audit --no-fund && npm run build) >logs/ui-build.log 2>&1 && ok "built (web/)" || { bad "the UI did not build" "see logs/ui-build.log"; exit 1; }
fi

echo "Docker images"
if [ $CHECK = 1 ]; then scripts/pull_images.sh --check | sed 's/^/  /' || true; elif [ $IMAGES = 1 ]; then scripts/pull_images.sh | sed 's/^/  /'; else echo "  skipped (--images)"; fi

echo "Models in $HF_HOME"
while read -r repo rev gb; do
  case $repo in ''|\#*) continue;; esac
  if [ $CHECK = 1 ]; then [ -d "$(snap "$repo" "$rev")" ] && ok "$repo" || todo "$repo ($gb GB)"
  elif [ $MODELS = 1 ]; then echo "  $repo ($gb GB)"; HF_HOME=$HF_HOME .venv-sr/bin/hf download "$repo" --revision "$rev" >/dev/null; ok "$repo"
  else echo "  skipped $repo (--models)"; fi
done < deploy/models.lock
echo "  D3 (vllm-sr/d3-lite, 1.7 GB) is downloaded by the router on its first start"
[ $CHECK = 1 ] && { [ $BAD = 0 ]; exit; }
[ $BAD = 0 ] && echo "Done. Next: ./up.sh, then open http://127.0.0.1:8610"
