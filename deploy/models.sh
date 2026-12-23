#!/bin/bash
# The two model servers, both on 127.0.0.1 and by default on one MI300X.
#   deploy/models.sh up              start Qwen4 (:8680) and Glimmer 1.5 (:8611); what already runs is left alone
#   deploy/models.sh up qwen         only Qwen4 (GLIMMER=standin mode)
#   deploy/models.sh restart         start both again, for example after a GPU freeze
#   deploy/models.sh wait [seconds]  wait until they answer (the first start takes 5 to 10 minutes)
#   deploy/models.sh down            remove both containers
#
# Both models must never work at the same moment on one GPU: with both busy, ours froze after about 2 minutes (docs/TROUBLESHOOTING.md).
# The engine sends one model call at a time. Do not send other work to these ports while an app is being built.
#
# Settings: HF_HOME (model folder), QWEN_GPU and GLIMMER_GPU (which GPU, default 0), QKV and GKV (GiB of cache, default 24 and 20)
set -euo pipefail; cd "$(dirname "$0")"
HF=${HF_HOME:-$HOME/.cache/huggingface}; NET=quickbits-vllm-sr-network; HUB=/root/.cache/huggingface/hub
image() { awk -v n="$1" '$1 ~ n {split($1, t, ":"); print t[1] "@" $2}' images.lock; }
snap() { awk -v r="$1" -v h="$HUB" '$1 == r {gsub("/", "--", $1); print h "/models--" $1 "/snapshots/" $2}' models.lock; }
exists() { docker inspect "$1" >/dev/null 2>&1; }
running() { [ "$(docker inspect -f '{{.State.Running}}' "$1" 2>/dev/null)" = true ]; }
free_port() { ! (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null || { echo "port $1 is already used by another program"; exit 1; }; }

start() { # container, port, gpu, image, vllm arguments ...
  local name=$1 port=$2 gpu=$3 img=$4; shift 4
  if running "$name"; then echo "$name is already running"; return; fi
  if exists "$name"; then docker rm -f "$name" >/dev/null; fi
  free_port "$port"
  docker network inspect $NET >/dev/null 2>&1 || docker network create $NET >/dev/null
  # Fixed cache sizes: left alone, vLLM grows its cache into free GPU memory and the second model no longer fits. The volume keeps compiled graphs.
  docker run -d --name "$name" --network $NET -p "127.0.0.1:$port:8000" \
    --device /dev/kfd --device /dev/dri --group-add video --ipc host --security-opt seccomp=unconfined --log-opt max-size=50m --log-opt max-file=3 \
    -e HIP_VISIBLE_DEVICES="$gpu" -e GPU_MAX_HW_QUEUES=2 -e VLLM_ROCM_USE_AITER=1 -e HF_HUB_OFFLINE=1 -e HF_MODULES_CACHE=/tmp/hf_modules \
    -v "$HF:/root/.cache/huggingface:ro" -v quickbits-vllm-cache:/root/.cache/vllm "$img" "$@" \
    --gpu-memory-utilization 0.4 --no-enable-extensible-kv-cache --enable-prefix-caching --enable-prompt-tokens-details --language-model-only --enable-auto-tool-choice >/dev/null
  echo "starting $name on :$port"
}
qwen() {
  start quickbits-qwen4 8680 "${QWEN_GPU:-0}" "$(image c0e35334)" "$(snap Qwen/Qwen4-35B-A3B-FP8)" --served-model-name qwen4-35b-a3b \
    --max-model-len 131072 --kv-cache-memory-bytes $((${QKV:-24} << 30)) --max-num-seqs 32 --trust-remote-code --reasoning-parser qwen4 --tool-call-parser qwen4 \
    --speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true,"draft_lm_head_quantization":"fp8"}'
}
glimmer() { # settings from the ROCm recipe in vLLM pull request 76805
  start quickbits-glimmer 8611 "${GLIMMER_GPU:-0}" "$(image 5abeebdb)" "$(snap meta-models/Muse-Glimmer-1.5-30B)" --served-model-name muse-glimmer-1.5-30b --generation-config auto \
    --max-model-len 131072 --kv-cache-memory-bytes $((${GKV:-20} << 30)) --max-num-seqs 16 --reasoning-parser muse_glimmer --tool-call-parser muse_glimmer \
    --attention-backend ROCM_AITER_FA --quantization fp8_per_channel --compilation-config '{"cudagraph_mode":"FULL_DECODE_ONLY","pass_config":{"fuse_norm_quant":false}}' \
    --speculative-config "{\"method\":\"dflash\",\"model\":\"$(snap meta-models/Muse-Glimmer-1.5-30B-assistant)\",\"num_speculative_tokens\":5,\"attention_backend\":\"TRITON_ATTN\"}"
}
ready() {
  local end=$((SECONDS + $1)) c p
  for cp in quickbits-qwen4:8680 quickbits-glimmer:8611; do
    c=${cp%:*} p=${cp#*:}; exists "$c" || continue
    until curl -sf -m 2 "localhost:$p/health" >/dev/null; do
      running "$c" || { echo "$c stopped. Its last lines:"; docker logs --tail 15 "$c"; return 1; }
      [ $SECONDS -lt $end ] || { echo "$c is not ready yet (docker logs -f $c)"; return 1; }
      sleep 2
    done; echo "$c is ready"
  done
}
down() { for c in quickbits-qwen4 quickbits-glimmer; do if exists $c; then docker rm -f $c >/dev/null; echo "removed $c"; fi; done; }
case ${1:-} in
  up) qwen; [ "${2:-}" = qwen ] || glimmer;;
  restart) both=0; exists quickbits-glimmer && both=1; down; qwen; [ $both = 0 ] || glimmer;;
  wait) ready "${2:-900}";;
  down) down;;
  *) sed -n '2,12p' models.sh | sed 's/^# \{0,1\}//'; exit 1;;
esac
