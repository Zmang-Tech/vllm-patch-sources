# vLLM patch sources for Moore Threads M1000 SoC

<p align="center">
  <b>English</b> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="docs/INSTALL.md">Install</a> ·
  <a href="docs/PATCHES.md">Patches</a> ·
  <a href="docs/MODELS.md">Models</a> ·
  <a href="docs/BUILD.md">Build</a> ·
  <a href="docs/RELEASE.md">Release</a>
</p>

<p align="center">
  <a href="https://github.com/Zmang-Tech/vllm-patch-sources/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Zmang-Tech/vllm-patch-sources/actions/workflows/ci.yml/badge.svg?branch=vllm-patch-for-mthreads-m1000-soc"></a>
  <a href="https://github.com/Zmang-Tech/vllm-patch-sources/releases/tag/vllm-m1000-soc-patch-v0.0.2"><img alt="Release" src="https://img.shields.io/badge/release-vllm--m1000--soc--patch--v0.0.2-blue"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.10-blue">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Linux%20aarch64-lightgrey">
  <img alt="Backend" src="https://img.shields.io/badge/backend-MUSA%205.2.0-green">
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-yellow.svg"></a>
</p>

A patch-and-build workspace for running [vLLM](https://github.com/vllm-project/vllm)
and [vLLM-Omni](https://github.com/vllm-project/vllm-omni) on **Moore Threads
M1000 SoC** development boards. It keeps the upstream vendor sources, the small
set of board-specific patches, the prebuilt `aarch64` wheels and the validated
multi-stage model deployment configs in one place, so a board can be
provisioned from a single tagged release.

The current release line is `vllm-m1000-soc-patch-v0.0.2` on branch
[`vllm-patch-for-mthreads-m1000-soc`](https://github.com/Zmang-Tech/vllm-patch-sources/tree/vllm-patch-for-mthreads-m1000-soc).

## What this repository contains

| Directory | Purpose |
| --- | --- |
| [`patches/`](patches/README.md) | Board-specific patches for MATE, vLLM and vLLM-Omni (5 patches, each generated against a pinned upstream revision) |
| [`source_codes/`](source_codes/README.md) | Vendor source snapshots used for the build (MATE `v0.2.7`, vLLM-MUSA `v0.28.0-dev` + vendored vLLM `v0.28.0`, vLLM-Omni `v0.28.0` already carrying the board patches); archives live in the release assets |
| [`wheel/`](wheel/README.md) | Prebuilt wheels for the MUSA / `aarch64` / CPython 3.10 stack, with `SHA256SUMS` |
| [`models/`](models/README.md) | Validated deployment configs and launch scripts (currently Qwen3-TTS VoiceDesign) |
| [`assets/`](assets/) | Images used by the documentation |
| [`scripts/`](scripts/) | Fetch, patch, build, package and release automation |
| [`docs/`](docs/) | Install, patch, model, build and release guides |
| `.github/workflows/` | CI (validation + release packaging) and on-demand source verification |

### Pipeline at a glance

```mermaid
flowchart LR
    subgraph Upstream["Upstream vendor sources"]
        M["MATE v0.2.7"]
        V["vLLM v0.28.0<br/>(vendored in vLLM-MUSA)"]
        O["vLLM-Omni v0.28.0"]
        MU["vLLM-MUSA v0.28.0-dev"]
    end
    subgraph Patch["Board adaptation (this repo)"]
        P["patches/<br/>mate · vllm · vllm_omni"]
    end
    subgraph Build["Wheel build (MUSA aarch64, CPython 3.10)"]
        W["wheel/*.whl<br/>mate · vllm · vllm_musa · vllm_omni"]
    end
    subgraph Board["M1000 MQ50 (MP22, 16 GiB)"]
        S["vllm-omni serve<br/>Qwen3-TTS VoiceDesign"]
    end
    M --> P
    V --> P
    O --> P
    MU --> W
    P --> W
    W --> S
```

## Verified configuration

| Item | Value |
| --- | --- |
| Board | Moore Threads **M1000 MQ50** (MP22), `mtgpu` / `mt-igpu`, **16 GiB unified memory** |
| CPU / OS | Linux `aarch64`, Ubuntu 22.04 userspace |
| MUSA stack | MUSA **5.2.0**, PyTorch / `torch_musa` **2.11.0.post2**, `torchada` 0.1.95 |
| Python | CPython **3.10** |
| Engine | vLLM `0.28.1.dev0`, vLLM-MUSA plugin `0.1.28`, vLLM-Omni `0.28.0+musa`, MATE `0.2.7` |
| Workload | Qwen3-TTS VoiceDesign, two-stage talker → code2wav, `TRITON_ATTN`, `enforce_eager` |

### Measured run (Qwen3-TTS VoiceDesign)

![vLLM-Omni Qwen3-TTS VoiceDesign request statistics on the M1000 SoC board](assets/qwen3_tts_voice_design_omni.png)

The screenshot above is the server log of a `POST /v1/audio/speech` request on
the board (VoiceDesign model, `stream=false`):

* **13.44 s** of 24 kHz audio (322,560 frames) returned in **645,164 bytes** WAV
* end-to-end **102.4 s** for the first request (includes warm-up/compile), stage 0
  TTFT 662.6 ms, stage 1 TTFT 1,253.6 ms
* HTTP 200 from `http://127.0.0.1:7070/v1/audio/speech`
* both stages stay inside the 16 GiB unified memory budget with the low-memory
  deploy config committed in [`models/`](models/README.md)

## Quick start

### 1. Get the release assets

```bash
export RELEASE_TAG=vllm-m1000-soc-patch-v0.0.2
git clone --branch vllm-patch-for-mthreads-m1000-soc \
  https://github.com/Zmang-Tech/vllm-patch-sources.git
cd vllm-patch-sources
git checkout "${RELEASE_TAG}"          # the tag archive contains wheel/ as well
```

Download the source snapshots (they are too large to commit to git):

```bash
./scripts/fetch_sources.sh             # -> source_codes/*.tar.gz, verifies SHA256SUMS
```

Or grab every artifact from the release page with the GitHub CLI:

```bash
gh release download "${RELEASE_TAG}" --repo Zmang-Tech/vllm-patch-sources
```

### 2. Install the wheels on the board

The MUSA PyTorch stack (`torch` / `torch_musa` 2.11.0.post2, MUSA 5.2.0) must
already be installed and visible in the image. Then install the four wheels in
this order, always with `--no-deps`:

```bash
python -m pip install --no-deps ./wheel/mate-0.2.7-py3-none-any.whl
python -m pip install --no-deps ./wheel/vllm-0.28.1.dev0+g2cf0a6915.d20261209.empty-cp310-cp310-linux_aarch64.whl
python -m pip install --no-deps ./wheel/vllm_musa-0.1.28-cp310-cp310-linux_aarch64.whl
python -m pip install --no-deps ./wheel/vllm_omni-0.28.0+musa-py3-none-any.whl

cd wheel && sha256sum -c SHA256SUMS && cd ..
python -c "from vllm_musa import musa_platform_plugin; print('MUSA plugin loaded')"
```

Detailed prerequisites, environment variables and troubleshooting live in
[`docs/INSTALL.md`](docs/INSTALL.md).

### 3. Serve a model

```bash
export MUSA_VISIBLE_DEVICES=0
export VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_PLUGINS=musa,musa_custom_ops
export VLLM_OMNI_SNAKE_TRITON=0      # patch vllm_omni/0003: keep Triton off the tiny Snake op

cd models/configs/Qwen3-TTS-VoiceDesign
# edit the model path in run_tts.sh, then:
bash run_tts.sh
```

The server listens on `http://0.0.0.0:7070` and exposes the vLLM-Omni
OpenAI-compatible API. Synthesize speech with:

```bash
curl -s http://127.0.0.1:7070/v1/audio/speech \
  -H "Content-Type: application/json" \
  -d '{
        "model": "VoiceDesign",
        "input": "Hello from the M1000 SoC board.",
        "response_format": "wav"
      }' --output hello.wav
```

Voice-design fields (voice description / reference audio) depend on the
checkpoint variant; see [`docs/MODELS.md`](docs/MODELS.md) for the exact request
shape used in the validated run.

The deploy config, the exact overrides used for the validated run and the
latency expectations are documented in [`docs/MODELS.md`](docs/MODELS.md).

### 4. Apply the patches yourself (optional)

```bash
./scripts/fetch_sources.sh --extract ./src
./scripts/apply_patches.sh --src-dir ./src --check   # report only
./scripts/apply_patches.sh --src-dir ./src           # apply what is missing
```

Each patch, its upstream base revision and its status against the bundled
snapshots is listed in [`patches/README.md`](patches/README.md) and
[`docs/PATCHES.md`](docs/PATCHES.md). The script is idempotent and checks the
`v0.28.0` tag out of the bundled vLLM-Omni clone when needed.

### 5. Rebuild the wheels (optional)

The shipped wheels are the canonical artifacts; rebuilding needs the vendor
MUSA toolchain. See [`docs/BUILD.md`](docs/BUILD.md) and
`./scripts/build_wheels.sh --help`.

## Patches at a glance

| Patch | Target | Problem solved |
| --- | --- | --- |
| [`mate/0001-mha-interface-mutlass-backend.patch`](patches/mate/0001-mha-interface-mutlass-backend.patch) | `mate/mha_interface.py` | MP22 board: pin MATE attention to `mutlass`, because `mubin` needs MP31 |
| [`vllm/0001-triton-attn-musa-native-kv-cache.patch`](patches/vllm/0001-triton-attn-musa-native-kv-cache.patch) | `vllm/v1/attention/backends/triton_attn.py` | Use the native MUSA reshape-and-cache op; the Triton kernel is rejected by the MP22 driver |
| [`vllm_omni/0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch`](patches/vllm_omni/0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch) | `qwen3_tts_code2wav.py` | Do not drain the 3.57 GiB talker checkpoint generator while loading the decoder |
| [`vllm_omni/0002-qwen3-code-predictor-enforce-eager.patch`](patches/vllm_omni/0002-qwen3-code-predictor-enforce-eager.patch) | `qwen3_code_predictor.py` | Honour `--enforce-eager`; avoid a second Dynamo/Inductor working set |
| [`vllm_omni/0003-snake-activation-tl-and-eager-env.patch`](patches/vllm_omni/0003-snake-activation-tl-and-eager-env.patch) | `snake_activation.py` | Import `triton.language` at module level and add `VLLM_OMNI_SNAKE_TRITON=0` opt-out |

## Releases and versioning

| Item | Value |
| --- | --- |
| Branch | `vllm-patch-for-mthreads-m1000-soc` |
| Release tag | `vllm-m1000-soc-patch-v0.0.2` |
| Tag archive | `vllm-m1000-soc-patch-v0.0.2.zip` (contains `wheel/*.whl`, patches, model configs, docs) |
| Release page | <https://github.com/Zmang-Tech/vllm-patch-sources/releases/tag/vllm-m1000-soc-patch-v0.0.2> |

The release attaches the four wheels, the bundled
`vllm-m1000-soc-patch-v0.0.2.zip`, the `SHA256SUMS` files and the three large
source archives. [`docs/RELEASE.md`](docs/RELEASE.md) documents the naming
scheme and the publishing steps; `scripts/publish_release.py` automates them.

`vllm-m1000-soc-patch-v0.0.2` rebuilds all four wheels from the refreshed,
already-patched vendor snapshots (the vLLM-Omni archive is now a pre-patched
`v0.28.0` worktree at version `0.28.0+musa`). The earlier
`vllm-m1000-soc-patch-v0.0.1` tag and release are kept immutable for
reproducibility; see [`CHANGELOG.md`](CHANGELOG.md).

## Continuous integration

| Workflow | Trigger | What it checks |
| --- | --- | --- |
| [`ci.yml`](.github/workflows/ci.yml) | push / pull request | repository layout, README ↔ docs links, wheel metadata + checksums, patch syntax, YAML configs, shell scripts, and builds the release bundle as an artifact |
| [`release.yml`](.github/workflows/release.yml) | tag `vllm-m1000-soc-patch-*` | re-runs validation, builds `vllm-m1000-soc-patch-<version>.zip` and publishes the GitHub release with the wheels |
| [`verify-sources.yml`](.github/workflows/verify-sources.yml) | manual dispatch | downloads the release source archives and proves the patches apply to them |

Runtime validation (booting the engine, synthesizing audio) can only run on the
M1000 board; the repository therefore ships `docs/MODELS.md` as the manual
acceptance procedure.

## Repository layout

```text
vllm-patch-sources/
├── assets/                      # documentation images
├── docs/                        # install / patches / models / build / release guides
├── models/                      # validated deploy configs + launch scripts
├── patches/                     # board-specific patches (mate, vllm, vllm_omni)
├── scripts/                     # fetch / patch / build / validate / package / publish
├── source_codes/                # source snapshot documentation + SHA256SUMS
├── wheel/                       # prebuilt aarch64 wheels + SHA256SUMS
├── README.md                    # this file
├── README.zh-CN.md              # 简体中文
├── CHANGELOG.md
├── LICENSE                      # MIT
└── .github/workflows/           # CI, release and source verification
```

## Troubleshooting

| Symptom | Likely cause / fix |
| --- | --- |
| `Triton Error [MUSA]: invalid argument` while decoding | Missing `patches/vllm/0001`; the Triton KV-cache kernel cannot run on MP22 |
| `mubin` / FMHA failure at startup | MATE picked the `mubin` backend; apply `patches/mate/0001` (MP22 needs `mutlass`) |
| `EngineDeadError` or kernel OOM kill during startup | Automatic KV pool too large on 16 GiB unified memory; keep `kv_cache_memory_bytes` pinned (64 MiB for stage 0) |
| Very slow first TTS request | Expected: compile/warm-up on first request; later requests reuse graphs |
| TTS output empty / HTTP 400 | Ensure `min_tokens: 2` for the talker stage (committed in the deploy YAML) |
| `NameError: tl` from the Snake kernel | Apply `patches/vllm_omni/0003` and/or export `VLLM_OMNI_SNAKE_TRITON=0` |
| pip tries to install CUDA PyTorch | Always install these wheels with `--no-deps`; use the MUSA package index for the torch stack |

## Contributing

Board-specific fixes are welcome. Please read
[`patches/README.md`](patches/README.md) for the patch conventions and
[`docs/RELEASE.md`](docs/RELEASE.md) for the release process. New deployment
recipes go to `models/configs/<Model>/` together with a measured run.

## License

This repository is released under the [MIT License](LICENSE). The vendor sources
and wheels in the release assets keep their own licenses:
MATE and vLLM-MUSA are Apache-2.0, vLLM and vLLM-Omni are Apache-2.0, and
PyTorch / `torch_musa` are BSD-style. Review those licenses before
redistributing the binaries.

## Acknowledgements

Upstream projects: [vLLM](https://github.com/vllm-project/vllm),
[vLLM-Omni](https://github.com/vllm-project/vllm-omni),
[vLLM-MUSA](https://github.com/MooreThreads/vllm-musa),
[MATE](https://github.com/MooreThreads/mate),
[torch_musa](https://github.com/MooreThreads/torch_musa) and
[torchada](https://github.com/MooreThreads/torchada).
Thanks to the Moore Threads and vLLM communities for the MUSA stack.
