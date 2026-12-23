# Troubleshooting

Start with `scripts/smoke.sh`: it asks D3 and each model one question through the router. The engine's log is `logs/engine.log`. For the rest use `docker ps` and `docker logs <name>`.

## Installing

| You see | Do |
|---|---|
| Chromium does not start | `sudo .venv/bin/playwright install-deps chromium`, then run `./install.sh` again |
| The model download stops or is limited | Run `./install.sh --models` again, it continues. Set `HF_TOKEN` to a free Hugging Face token |
| Not enough disk | Models: `export HF_HOME=/data/models` for both `install.sh` and `up.sh`. Images go to Docker's own folder, usually `/var/lib/docker` |
| `DIFF` next to an image | You already have that tag in another version. Nothing is replaced. The models still start from the pinned version |

## Starting

| You see | Do |
|---|---|
| A port is already used | Quick Bits needs 8610 (UI), 8680 and 8611 (models), 17899 and 17700 (router and its dashboard). Find the program with `ss -ltnp` |
| A model stopped while loading, out of memory | Something else holds GPU memory. Both models need about 146 GiB free (`rocm-smi --showmeminfo vram`) |
| A model cannot find its files | `HF_HOME` must be the folder that `install.sh --models` used |
| The first start is slow | Loading and compiling takes 5 to 10 minutes. Later starts are faster because compiled graphs are kept in the Docker volume `quickbits-vllm-cache` |
| D3 answers take many seconds | The router has too few CPU cores. It gets 60% of them; set `ROUTER_CPUS=0-31`, for example, and run `router/up.sh` |

## The GPU freezes

**Signs:** a build stands still, and `docker logs quickbits-qwen4` shows running requests but 0 tokens/s.

**Fix:** `deploy/models.sh restart`.

**Cause:** both models worked at the same moment. In our test the GPU stopped after about 2 minutes of that ([log](../results/gpu_freeze_both_at_once.txt), `evals/gpu_freeze.py`). The engine therefore sends one model call at a time. Other programs that call the model ports directly go around this.

**With two GPUs** you can give each model its own: `GLIMMER_GPU=1 ./up.sh`. We have not tested this.
