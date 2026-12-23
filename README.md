# Quick Bits

[![Platform: AMD MI300X / ROCm](https://img.shields.io/badge/platform-AMD%20MI300X%20%2F%20ROCm-ED1C24?logo=amd&logoColor=white)](#set-it-up-on-your-mi300x)
[![vLLM Semantic Router](https://img.shields.io/badge/router-vLLM--SR%200.5-30A2FF)](docs/HOW-IT-WORKS.md#the-routes)
[![vLLM](https://img.shields.io/badge/serving-vLLM-30A2FF)](deploy/models.sh)
[![Models: Qwen4 + Glimmer 1.5](https://img.shields.io/badge/models-Qwen4%20%2B%20Glimmer%201.5-7A5AF8)](deploy/models.lock)
[![Decisions: D3](https://img.shields.io/badge/decisions-D3%20on%20CPU-0F8F7E)](docs/HOW-IT-WORKS.md#what-d3-decides)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)](requirements.txt)
[![React 19](https://img.shields.io/badge/UI-React%2019-61DAFB?logo=react&logoColor=black)](ui/)
[![License: not yet chosen](https://img.shields.io/badge/license-not%20yet%20chosen-lightgrey)](#license-and-credits)

**One prompt in, one small web app out, made for the phone, usually in under a minute. Two open models share the work, and you watch the router decide who does what.**

![A kanban board built from one sentence](docs/media/build.gif)

Type "a kanban board with drag and drop". Quick Bits plans it, designs it, writes it, opens it in a hidden browser, tries every feature, fixes what fails, and hands you a web app you can use right away in the iPhone frame on the page. Everything runs on one AMD MI300X, with no cloud API.

## Why two models

Most steps of building an app are small. Only some need a strong coder. [vLLM Semantic Router](https://github.com/vllm-project/semantic-router) reads each request and sends it to the right model:

| Model | Runs on | Gets |
|---|---|---|
| **Qwen4** 35B-A3B, about 490 tokens/s | GPU | Plans, design, simple apps, test plans, text and style |
| **Glimmer** 1.5 30B, 200 to 300 tokens/s | GPU | Apps with real logic, bugs, second opinions, anything that was not right the first time |
| **D3** lite, a small decision model | CPU | Yes or no questions: does this need real logic, did the feature work, does the page break your rule |

The engine never names a model. It says what kind of step it is on, and the router picks.

## What you can do

**Watch every request find its model.** The flowchart lights up live, with D3's score, first token time, speed and cost for each request.

**Say "that's still not right".** D3 notices the complaint, and the next try goes to Glimmer with more thinking, never back to the quick model.

![A complaint goes to Glimmer with more thinking](docs/media/escalation.gif)

**Set your own rules in plain words.** "No blue anywhere", "Must have a reset button", "Friendly tone". Rules that cannot be checked are turned away. The rest are checked on the finished app and fixed if broken.

**Use the app right there.** It runs in an iPhone-sized frame (402 x 812 points), and tapping, typing and dragging all work.

![Some of the 15 example apps](docs/media/apps.png)

**See what routing saves.** Cost and time are compared with sending every request to Glimmer. Both are estimates: the same tokens at public list prices, and Glimmer's measured speed.

## Set it up on your MI300X

**You need**

| | |
|---|---|
| GPU | One AMD Instinct MI300X (192 GB). Both models together use about 146 GiB |
| Host | Linux with the ROCm driver, Docker, Python 3.12+, Node 18+. Tested on Ubuntu 24.04 |
| CPU and RAM | 16+ cores (D3 runs on the CPU), 96 GB+ RAM |
| Disk | About 210 GB: models 118 GB, Docker images 82 GB, the rest under 5 GB |

**Run it**

```bash
git clone https://github.com/madhusoodhans/quick-bits.git && cd quick-bits

./install.sh --check              # only reports what is missing
./install.sh --images --models    # Python, UI, Docker images, models
./up.sh                           # the first start takes 5 to 10 minutes and ends with a self-test
```

Open **http://127.0.0.1:8610**. From a laptop: `ssh -L 8610:localhost:8610 user@server`.

To keep the models on a larger disk, run `export HF_HOME=/data/models` before `install.sh` and `up.sh`. Every model and image is pinned to the exact version we tested ([models](deploy/models.lock), [images](deploy/images.lock)).

| Command | Does |
|---|---|
| `./down.sh` | Stops everything. Your apps stay in `data/` |
| `KEEP_GPU=1 ./down.sh` | Stops all but the models, so the next start is quick |
| `scripts/smoke.sh` | Checks D3 and both models through the router |
| `GLIMMER=standin ./up.sh` | Runs with Qwen4 only. Routing stays real, and the screen says that Qwen4 answers for Glimmer |
| `deploy/models.sh restart` | Starts both models again, for example after a GPU freeze |

> [!IMPORTANT]
> **Both models must not work at the same moment on one GPU.** In our tests an MI300X froze after about 2 minutes with both busy. Quick Bits sends one model call at a time, so it does not happen in normal use. Do not send other work to ports 8680 and 8611 while an app is being built.

Something not working? See [Troubleshooting](docs/TROUBLESHOOTING.md).

## How it works

```mermaid
flowchart LR
  B["Browser<br/>React"] -->|":8610"| E["Engine<br/>plan, design, write, check, fix"]
  E <--> H["Hidden browser<br/>tries every feature"]
  E -->|":17899, which step is it?"| R["vLLM Semantic Router"]
  R --- D["D3 lite<br/>on the CPU"]
  R -->|"small jobs"| Q["Qwen4<br/>:8680"]
  R -->|"real logic, bugs, not right yet"| G["Glimmer 1.5<br/>:8611"]
  Q --- X["one MI300X"]
  G --- X
```

All ports are open to this machine only. The routes, D3's questions, the prompts and our measurements are in [How it works](docs/HOW-IT-WORKS.md).

## License and credits

**This project's own license has not been chosen yet**, so no license file is included. Until one is added, all rights are reserved by the authors.

Built with [vLLM Semantic Router](https://github.com/vllm-project/semantic-router), [vLLM](https://github.com/vllm-project/vllm), [Qwen4-35B-A3B-FP8](https://huggingface.co/Qwen/Qwen4-35B-A3B-FP8), [Muse Glimmer 1.5](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B), [Playwright](https://playwright.dev) and [Arc UI](https://uiarc.dev) components. The apps are web apps designed for an iPhone screen, not native iOS apps. iPhone is a trademark of Apple Inc., which is not connected with this project.
