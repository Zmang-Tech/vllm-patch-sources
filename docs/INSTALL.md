# Installation on the M1000 board

This page walks through installing the prebuilt wheels on a Moore Threads
M1000 SoC board (MUSA, `aarch64`, CPython 3.10). For applying patches to the
vendor sources or rebuilding wheels, start from
[`BUILD.md`](BUILD.md) after reading this page.

## 1. Prerequisites

| Requirement | Details |
| --- | --- |
| Board | M1000 MQ50 (MP22), `mtgpu` / `mt-igpu`, 16 GiB unified memory |
| OS / arch | Linux `aarch64` (Ubuntu 22.04 userspace), kernel + `mtgpu` driver from the board image |
| MUSA stack | MUSA **5.2.0**, PyTorch / `torch_musa` **2.11.0.post2**, `torchada` **0.1.95** |
| Python | CPython **3.10** (`python3.10 -V`); the `vllm_musa` wheel is `==3.10.*` |
| Other deps | `apache-tvm-ffi`, `tilelang-musa` (MATE optional backends) — provided by the MUSA image / Moore Threads index |
| Disk | ~3 GiB free for wheels + model weights (model weights not included) |

The board image must already provide the MUSA PyTorch stack. The wheels in
`wheel/` intentionally do **not** pull PyTorch as a dependency: installing them
with `--no-deps` guarantees pip never replaces `torch_musa` with a CUDA or CPU
build from public PyPI.

Sanity check before installing:

```bash
python3.10 -V
python -c "import torch, torch_musa; print(torch.__version__, torch.musa.is_available())"
```

## 2. Get the repository and artifacts

```bash
export RELEASE_TAG=vllm-m1000-soc-patch-v0.0.2
git clone --branch vllm-patch-for-mthreads-m1000-soc \
  https://github.com/Zmang-Tech/vllm-patch-sources.git
cd vllm-patch-sources
git checkout "${RELEASE_TAG}"

# wheel/ is part of the tag archive; large source snapshots are release assets
./scripts/fetch_sources.sh --verify-only   # if you already have source_codes/*.tar.gz
```

If you only need the wheels, download them from the release page:

```bash
gh release download "${RELEASE_TAG}" --repo Zmang-Tech/vllm-patch-sources \
  --pattern '*.whl' --pattern '*SHA256SUMS*'
```

## 3. Install the wheels

Install in dependency order, always with `--no-deps`:

```bash
python -m pip install --no-deps ./wheel/mate-0.2.7-py3-none-any.whl
python -m pip install --no-deps ./wheel/vllm-0.28.1.dev0+g2cf0a6915.d20261209.empty-cp310-cp310-linux_aarch64.whl
python -m pip install --no-deps ./wheel/vllm_musa-0.1.28-cp310-cp310-linux_aarch64.whl
python -m pip install --no-deps ./wheel/vllm_omni-0.28.0+musa-py3-none-any.whl
```

Verify:

```bash
cd wheel && sha256sum -c SHA256SUMS && cd ..
python -c "from vllm_musa import musa_platform_plugin; print('MUSA plugin loaded')"
python -c "from vllm_musa.platform import mtml_available; print('mtml_available:', mtml_available)"
python -c "import vllm, vllm_omni; print(vllm.__version__, vllm_omni.__version__)"
mate check
vllm_collect_env
```

`mate check` / `vllm_collect_env` output is the fastest thing to attach to a bug
report.

## 4. Environment variables

Set these in the serving shell (or in the board image):

| Variable | Value | Why |
| --- | --- | --- |
| `MUSA_VISIBLE_DEVICES` | `0` (or your device list) | Authoritative device list for the MUSA plug-in |
| `VLLM_WORKER_MULTIPROC_METHOD` | `spawn` | Required multiprocessing start method on this stack |
| `VLLM_PLUGINS` | `musa,musa_custom_ops` | Load the MUSA platform plugin and custom ops |
| `VLLM_OMNI_SNAKE_TRITON` | `0` | Keep the Triton SnakeBeta kernel off the eager path (patch `vllm_omni/0003`); saves ~1 GiB of compiler memory on the board |
| `VLLM_MUSA_IMAGE` (optional) | `registry.mthreads.com/...` | Only for the container image route |

## 5. Next steps

* Serve Qwen3-TTS VoiceDesign with the validated config:
  [`MODELS.md`](MODELS.md)
* Understand the five board patches: [`PATCHES.md`](PATCHES.md)
* Rebuild the wheels: [`BUILD.md`](BUILD.md)

## Troubleshooting

| Symptom | Cause / fix |
| --- | --- |
| `ERROR: No matching distribution found` / CUDA `torch` being downloaded | A dependency resolution ran without `--no-deps`; reinstall with `--no-deps` and repair `torch_musa` |
| `ImportError: libmusa…` | The MUSA runtime is not installed or not on `LD_LIBRARY_PATH`; use the vendor board image |
| `ImportError: cannot import name 'musa_platform_plugin'` | The `vllm_musa` wheel was not installed or was shadowed by another install (`pip show vllm-musa`) |
| `Triton Error [MUSA]: invalid argument` | Missing `patches/vllm/0001`; see [`PATCHES.md`](PATCHES.md) |
| `EngineDeadError` during start-up | KV cache too large for 16 GiB unified memory; use the committed low-memory deploy config |
| `pip` says `requires-python ==3.10.*` | The board uses another interpreter; install CPython 3.10 and use it consistently |
