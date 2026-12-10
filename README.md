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
  <a href="https://github.com/Zmang-Tech/vllm-patch-sources/releases/tag/vllm-m1000-soc-patch-v0.1.0"><img alt="Release" src="https://img.shields.io/badge/release-vllm--m1000--soc--patch--v0.1.0-blue"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.12-blue">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Linux%20aarch64-lightgrey">
  <img alt="Backend" src="https://img.shields.io/badge/backend-MUSA%205.2.1-green">
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-yellow.svg"></a>
</p>

An **offline-first** patch-and-build workspace for running
[vLLM](https://github.com/vllm-project/vllm),
[vLLM-Omni](https://github.com/vllm-project/vllm-omni) and the
[Moore Threads MUSA](https://github.com/MooreThreads/vllm-musa) stack on
**M1000 SoC** development boards. Each release ships the vendor sources, the
board patches, the validated model deployment configs **and a complete Python
3.12 wheelhouse**, so a board without network access can be provisioned from a
single tag bundle.

The current release is `vllm-m1000-soc-patch-v0.1.0` on branch
[`vllm-patch-for-mthreads-m1000-soc`](https://github.com/Zmang-Tech/vllm-patch-sources/tree/vllm-patch-for-mthreads-m1000-soc).

## What this repository contains

| Directory | Purpose |
| --- | --- |
| [`patches/`](patches/README.md) | Board-specific patches for MATE, vLLM, vLLM-MUSA and vLLM-Omni (9 patches in 4 groups) |
| [`source_codes/`](source_codes/README.md) | Vendor source snapshots (MATE `v0.2.7`, vLLM-MUSA `v0.28.0-dev` + vendored vLLM `v0.28.0`, vLLM-Omni `v0.28.0`); archives are release assets |
| [`wheel/`](wheel/README.md) | Complete offline wheelhouse (206 wheels + `libs/`, 865 MiB) tracked with **Git LFS**, plus the `SHA256SUMS` manifest; `git lfs pull` materialises it, or use the release tag bundle |
| [`requirements312.txt`](requirements312.txt), [`constraints312.txt`](constraints312.txt) | Python 3.12 dependency list and torch/MUSA stack pins for the offline wheelhouse |
| [`musa_sdk/`](musa_sdk/) | MUSA SDK / clang compatibility shim (`new`, `crt/host_defines.h`) used when compiling kernels from source |
| [`models/`](models/README.md) | Validated vLLM-Omni deployment configs and launch scripts |
| [`assets/`](assets/) | Images used by the documentation |
| [`scripts/`](scripts/) | Fetch, patch, package, validate and publish automation |
| [`docs/`](docs/) | Install, patch, model, build and release guides |
| `.github/workflows/` | CI (validation), tag-driven release and source/patch verification |

### Delivery model

```mermaid
flowchart LR
    subgraph Repo["git repository (small)"]
        P["patches/ (9)"]
        S["source_codes + SHA256SUMS"]
        M["models/ + docs/ + scripts/"]
        W["wheel/ in Git LFS + manifest"]
    end
    subgraph Release["release vllm-m1000-soc-patch-v0.1.0"]
        B["tag bundle .zip: repo + 206 whls + libs (~866 MiB)"]
        R["repo-only .zip (docs/scripts)"]
        SRC["3 vendor source archives"]
    end
    subgraph Board["M1000 MQ50 (MP22, 16 GiB)"]
        I["python3.12 -m pip --no-index --find-links wheel"]
        E["vllm-omni serve (Qwen3-TTS)"]
    end
    P --> B
    S --> SRC
    W --> B
    B --> I
    SRC --> P
    I --> E
```

## Verified configuration

| Item | Value |
| --- | --- |
| Board | Moore Threads **M1000 MQ50** (MP22), `mtgpu` / `mt-igpu`, **16 GiB unified memory** |
| CPU / OS | Linux `aarch64`, Ubuntu 22.04 userspace |
| MUSA stack | MUSA **5.2.1** (MP22), PyTorch / `torch_musa` **2.11.0.post1+musa5.2.1mp22**, `torchada` 0.1.95 |
| Python | CPython **3.12** |
| Accelerator libs | `triton_musa 3.2.0+musa5.2.1`, `flash_attn_3` / `flash_mla` / `flashinfer_python` / `sageattention` / `deep_gemm` `0.2.7+musa` |
| Engine | vLLM `0.28.1.dev0+g2cf0a6915.d20261210` (cp312), vLLM-MUSA `0.1.28` (cp312), vLLM-Omni `0.28.0+musa`, MATE `0.2.7` + `mate_mubin 0.2.7` |
| Workload | Qwen3-TTS VoiceDesign, two-stage talker → code2wav, `TRITON_ATTN`, `enforce_eager` |

### Measured run (Qwen3-TTS VoiceDesign)

![vLLM-Omni Qwen3-TTS VoiceDesign request statistics on the M1000 SoC board](assets/qwen3_tts_voice_design_omni.png)

The screenshot is the server log of a `POST /v1/audio/speech` request on the
board (VoiceDesign model, `stream=false`), recorded on the earlier CPython 3.10
stack with the same deployment configuration:

* **13.44 s** of 24 kHz audio (322,560 frames) returned in **645,164 bytes** WAV
* end-to-end **102.4 s** for the first request (includes warm-up/compile); stage 0
  TTFT 662.6 ms, stage 1 TTFT 1,253.6 ms
* HTTP 200 from `http://127.0.0.1:7070/v1/audio/speech`
* both stages stay inside the 16 GiB unified memory budget with the low-memory
  deploy config committed in [`models/`](models/README.md)

## Quick start

### 1. Get the release

```bash
export RELEASE_TAG=vllm-m1000-soc-patch-v0.1.0
git clone --branch vllm-patch-for-mthreads-m1000-soc \
  https://github.com/Zmang-Tech/vllm-patch-sources.git
cd vllm-patch-sources
git checkout "${RELEASE_TAG}"

# Offline-ready bundle (~866 MiB, includes the complete wheelhouse)
gh release download "${RELEASE_TAG}" --repo Zmang-Tech/vllm-patch-sources \
  --pattern "${RELEASE_TAG}.zip" --pattern "${RELEASE_TAG}.zip.sha256"
sha256sum -c "${RELEASE_TAG}.zip.sha256"
unzip "${RELEASE_TAG}.zip"
cd "${RELEASE_TAG}"

# Vendor sources (for rebuilding) are separate assets
./scripts/fetch_sources.sh
```

### 2. Install on the board (offline)

The wheelhouse in `wheel/` contains every wheel required by
[`requirements312.txt`](requirements312.txt). The torch/MUSA stack is pinned by
[`constraints312.txt`](constraints312.txt).

```bash
python3.12 -m pip install --no-index --find-links wheel -c constraints312.txt \
  torch==2.11.0.post1+musa5.2.1mp22 \
  torch_musa==2.11.0.post1+musa5.2.1mp22 \
  torchvision==0.26.0.post1+musa5.2.1mp22 \
  torchaudio==2.11.0+musa5.2.1mp22

python3.12 -m pip install --no-index --find-links wheel -c constraints312.txt \
  -r requirements312.txt

python3.12 -m pip install --no-index --find-links wheel --no-deps \
  mate-0.2.7-py3-none-any.whl mate_mubin-0.2.7-py3-none-any.whl \
  vllm-0.28.1.dev0+*.whl vllm_musa-0.1.28-*.whl vllm_omni-0.28.0+musa-py3-none-any.whl

python -c "from vllm_musa import musa_platform_plugin; print('MUSA plugin loaded')"
```

Full prerequisites, the optional `wheel/libs` `libstdc++` setup and
troubleshooting are in [`docs/INSTALL.md`](docs/INSTALL.md).

### 3. Serve a model

```bash
export MUSA_VISIBLE_DEVICES=0
export VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_PLUGINS=musa,musa_custom_ops
export VLLM_OMNI_SNAKE_TRITON=0      # keep the Triton Snake kernel off the eager path

cd models/configs/Qwen3-TTS-VoiceDesign
# edit the model path in run_tts.sh, then:
bash run_tts.sh
```

The server listens on `http://0.0.0.0:7070` and exposes the vLLM-Omni
OpenAI-compatible API:

```bash
curl -s http://127.0.0.1:7070/v1/audio/speech \
  -H "Content-Type: application/json" \
  -d '{
        "model": "VoiceDesign",
        "input": "Hello from the M1000 SoC board.",
        "response_format": "wav"
      }' --output hello.wav
```

The deploy config, overrides and acceptance procedure are in
[`docs/MODELS.md`](docs/MODELS.md).

### 4. Rebuild from vendor sources (optional)

```bash
./scripts/fetch_sources.sh --extract ./src
./scripts/apply_patches.sh --src-dir ./src --check   # read-only report
./scripts/apply_patches.sh --src-dir ./src           # apply the two missing patches
```

Nine patches in four groups are documented in [`patches/README.md`](patches/README.md).
The bundled snapshots already carry seven of them; `vllm_musa/0003` and
`vllm_omni/0004` are applied by the script. Rebuilding the wheels needs the
vendor MUSA toolchain — see [`docs/BUILD.md`](docs/BUILD.md).

## Patches at a glance

| Group / patch | Target | Problem solved |
| --- | --- | --- |
| `mate/0001` | `mate/mha_interface.py` | MP22: pin MATE attention to `mutlass` (`mubin` needs MP31) |
| `vllm/0001` | `vllm/v1/attention/backends/triton_attn.py` | Native MUSA KV-cache reshape; the Triton kernel is rejected on MP22 |
| `vllm_musa/0001` | `vllm_musa/model_executor/__init__.py` | Import Qwen3.5 GDN kernels optionally (TileLang may be absent) |
| `vllm_musa/0002` | `vllm_musa/custom_op_modules.py` | Skip missing TileLang modules during custom-op preload |
| `vllm_musa/0003` | `pyproject.toml` | Allow Python 3.12 (`requires-python >=3.10,<3.13`) |
| `vllm_omni/0001` | `qwen3_tts_code2wav.py` | Do not drain the 3.57 GiB talker checkpoint generator |
| `vllm_omni/0002` | `qwen3_code_predictor.py` | Honour `--enforce-eager` in the code predictor |
| `vllm_omni/0003` | `snake_activation.py` | Module-level `triton.language` import + `VLLM_OMNI_SNAKE_TRITON=0` |
| `vllm_omni/0004` | `vllm_omni/diffusion/data.py` | `StrEnum` fallback for Python 3.10 compatibility |

## Releases and versioning

| Item | Value |
| --- | --- |
| Branch | `vllm-patch-for-mthreads-m1000-soc` |
| Release tag | `vllm-m1000-soc-patch-v0.1.0` |
| Wheelhouse in git | Git LFS: `wheel/*.whl` + `wheel/libs/` (~865 MiB, `git lfs pull`) |
| Full tag bundle | `vllm-m1000-soc-patch-v0.1.0.zip` (~866 MiB: repo + materialised wheelhouse) |
| Repo bundle | `vllm-m1000-soc-patch-v0.1.0-repo.zip` (docs, patches, scripts, manifests) |
| Release page | <https://github.com/Zmang-Tech/vllm-patch-sources/releases/tag/vllm-m1000-soc-patch-v0.1.0> |

Earlier `v0.0.1` / `v0.0.2` tags were removed; `v0.1.0` is the single supported
release. The wheel binaries are tracked through **Git LFS** (`wheel/*.whl`,
`wheel/libs/`): a plain `git clone` contains pointers only, so run
`git lfs pull --include='wheel/**'` to materialise the 865 MiB wheelhouse, or
unpack the full tag bundle from the release page. The tracked
[`wheel/SHA256SUMS`](wheel/SHA256SUMS) manifest is the source of truth for the
hashes. The publishing steps are in [`docs/RELEASE.md`](docs/RELEASE.md).

## Continuous integration

| Workflow | Trigger | What it checks |
| --- | --- | --- |
| [`ci.yml`](.github/workflows/ci.yml) | push / pull request | repository layout, README ↔ docs links, wheelhouse manifest + key wheel metadata, patch syntax, YAML configs, shell scripts, and the repo bundle build |
| [`release.yml`](.github/workflows/release.yml) | tag `vllm-m1000-soc-patch-*` | re-runs validation, publishes the release with the repo bundle and checksum manifests |
| [`verify-sources.yml`](.github/workflows/verify-sources.yml) | manual dispatch | downloads the release source archives and verifies all nine patches against them |

Runtime validation (booting the engine, synthesizing audio) can only run on the
M1000 board; [`docs/MODELS.md`](docs/MODELS.md) is the manual acceptance
procedure.

## Repository layout

```text
vllm-patch-sources/
├── assets/                      # documentation images
├── constraints312.txt           # torch/MUSA stack pins for the offline wheelhouse
├── requirements312.txt          # Python 3.12 dependency list
├── docs/                        # install / patches / models / build / release guides
├── models/                      # validated deploy configs + launch scripts
├── musa_sdk/                    # MUSA SDK / clang compatibility shim
├── patches/                     # 9 board patches (mate, vllm, vllm_musa, vllm_omni)
├── scripts/                     # fetch / patch / package / validate / publish
├── source_codes/                # source snapshot documentation + SHA256SUMS
├── wheel/                       # wheelhouse manifest + README (binaries in release)
├── README.md                    # this file
├── README.zh-CN.md              # 简体中文
├── CHANGELOG.md
├── LICENSE                      # MIT
└── .github/workflows/           # CI, release and source verification
```

## Troubleshooting

| Symptom | Likely cause / fix |
| --- | --- |
| `No matching distribution found` during the offline install | A requirement was resolved outside `wheel/`; use `--no-index --find-links wheel` and the pinned `constraints312.txt` |
| `ImportError: GLIBCXX_3.4.xx not found` | Board `libstdc++` is older than the wheelhouse; add `wheel/libs` to `LD_LIBRARY_PATH` (see [`docs/INSTALL.md`](docs/INSTALL.md)) |
| `requires-python ==3.10.*` when installing vLLM-MUSA | You are on the old wheelhouse; v0.1.0 ships `vllm_musa` cp312 wheels |
| `Triton Error [MUSA]: invalid argument` while decoding | Missing `patches/vllm/0001` |
| `mubin` / FMHA failure at startup | MATE selected `mubin`; apply `patches/mate/0001` (MP22 needs `mutlass`) |
| `mubin`/TileLang warnings about Qwen3.5 GDN | Expected when TileLang is absent; the plug-in skips those kernels (`vllm_musa/0001-0002`) |
| `EngineDeadError` or kernel OOM kill during startup | Automatic KV pool too large on 16 GiB unified memory; keep `kv_cache_memory_bytes` pinned (64 MiB for stage 0) |
| TTS output empty / HTTP 400 | Ensure `min_tokens: 2` for the talker stage (committed in the deploy YAML) |

## Contributing

Board-specific fixes are welcome. Read [`patches/README.md`](patches/README.md)
for the patch conventions and [`docs/RELEASE.md`](docs/RELEASE.md) for the
release process. New deployment recipes go to `models/configs/<Model>/` with a
measured run.

## License

This repository is released under the [MIT License](LICENSE). The vendor sources
and wheels keep their own licenses: MATE and vLLM-MUSA are Apache-2.0, vLLM and
vLLM-Omni are Apache-2.0, and PyTorch / `torch_musa` are BSD-style. Review those
licenses before redistributing the binaries.

## Acknowledgements

Upstream projects: [vLLM](https://github.com/vllm-project/vllm),
[vLLM-Omni](https://github.com/vllm-project/vllm-omni),
[vLLM-MUSA](https://github.com/MooreThreads/vllm-musa),
[MATE](https://github.com/MooreThreads/mate),
[torch_musa](https://github.com/MooreThreads/torch_musa) and
[torchada](https://github.com/MooreThreads/torchada).
