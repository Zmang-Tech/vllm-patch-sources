# Installation on the M1000 board (offline)

This page installs the **offline Python 3.12 / MUSA 5.2.1 wheelhouse** shipped in
release `vllm-m1000-soc-patch-v0.1.1` on a Moore Threads M1000 SoC board. The
board does not need internet access: everything comes from the release tag
bundle. For applying patches to the vendor sources or rebuilding wheels, see
[`BUILD.md`](BUILD.md).

## 1. Prerequisites

| Requirement | Details |
| --- | --- |
| Board | M1000 MQ50 (MP22), `mtgpu` / `mt-igpu`, 16 GiB unified memory |
| OS / arch | Linux `aarch64` (Ubuntu 22.04 userspace) with the `mtgpu` driver |
| MUSA runtime | MUSA **5.2.1** (MP22 family) installed on the board image |
| Python | CPython **3.12** (`python3.12 -V`); the wheelhouse is `cp312` + `py3-none-any` |
| Disk | ~4 GiB free for the unpacked bundle + installation; model weights are separate |
| Network | **none required** after downloading the release bundle |

The wheelhouse contains PyTorch `2.11.0.post1+musa5.2.1mp22`, `torch_musa`,
`torchvision`, `torchaudio`, `triton_musa 3.2.0+musa5.2.1`, all vLLM/vLLM-MUSA/
vLLM-Omni/MATE wheels, the MUSA wrapper packages and every dependency listed in
`requirements312.txt` (79 packages, verified). Do not mix in wheels from PyPI:
the MUSA builds must not be replaced by CUDA/CPU builds.

## 2. Get and verify the release bundle

```bash
export RELEASE_TAG=vllm-m1000-soc-patch-v0.1.1
gh release download "${RELEASE_TAG}" --repo Zmang-Tech/vllm-patch-sources \
  --pattern "${RELEASE_TAG}.zip" --pattern "${RELEASE_TAG}.zip.sha256"
sha256sum -c "${RELEASE_TAG}.zip.sha256"
unzip "${RELEASE_TAG}.zip"
cd "${RELEASE_TAG}"
```

The bundle layout is the repository plus the complete wheelhouse:

```text
vllm-m1000-soc-patch-v0.1.1/
├── wheel/                  # 206 wheels + libs/ + SHA256SUMS
├── constraints312.txt
├── requirements312.txt
├── patches/  models/  docs/  scripts/  musa_sdk/
└── RELEASE_INFO.json
```

If you downloaded the repository only (git clone), the wheel binaries are Git
LFS pointers by default. Materialise them instead of using the full bundle:

```bash
git lfs install
git lfs pull --include="wheel/**"     # downloads the 865 MiB wheelhouse
```

The remaining steps work the same; everything is local afterwards.

## 3. Optional: use the bundled libstdc++

Board images with an older system `libstdc++` may fail to import the MUSA wheels
(`ImportError: GLIBCXX_3.4.xx not found`). The bundle includes a newer copy:

```bash
export LD_LIBRARY_PATH="$PWD/wheel/libs:${LD_LIBRARY_PATH:-}"
```

This is only needed when the import check in step 5 fails; keep it in the shell
or the service unit that launches `vllm-omni`.

## 4. Install the stack (offline)

All installs use `pip --no-index --find-links wheel`, so pip never reaches the
network and never substitutes a CUDA/CPU build.

### 4.1 PyTorch / MUSA stack (pinned)

```bash
python3.12 -m pip install --no-index --find-links wheel -c constraints312.txt \
  torch==2.11.0.post1+musa5.2.1mp22 \
  torch_musa==2.11.0.post1+musa5.2.1mp22 \
  torchvision==0.26.0.post1+musa5.2.1mp22 \
  torchaudio==2.11.0+musa5.2.1mp22
```

### 4.2 Runtime dependencies

```bash
python3.12 -m pip install --no-index --find-links wheel -c constraints312.txt \
  -r requirements312.txt
```

`requirements312.txt` covers vLLM, vLLM-Omni and model-runtime dependencies
(transformers, fastapi, tokenizers, audio/image libs, …). Every package has a
wheel in `wheel/`; pip only resolves local files.

### 4.3 Engine wheels

```bash
python3.12 -m pip install --no-index --find-links wheel --no-deps \
  mate-0.2.7-py3-none-any.whl \
  mate_mubin-0.2.7-py3-none-any.whl \
  vllm-0.28.1.dev0+g2cf0a6915.d20261210.empty-cp312-cp312-linux_aarch64.whl \
  vllm_musa-0.1.28-cp312-cp312-linux_aarch64.whl \
  vllm_omni-0.28.0+musa-py3-none-any.whl
```

`mate_mubin` is optional but recommended: it provides the pre-generated MATE
kernel artifacts and avoids lazy downloads on an offline board.

## 5. Verify the installation

```bash
python3.12 -c "import torch, torch_musa; print(torch.__version__, torch.musa.is_available())"
python3.12 -c "from vllm_musa import musa_platform_plugin; print('MUSA plugin loaded')"
python3.12 -c "from vllm_musa.platform import mtml_available; print('mtml_available:', mtml_available)"
python3.12 -c "import vllm, vllm_omni; print(vllm.__version__, vllm_omni.__version__)"
mate check
vllm_collect_env
```

Expected versions: torch/torch_musa `2.11.0.post1+musa5.2.1mp22`, vLLM
`0.28.1.dev0+g2cf0a6915.d20261210.empty`, vLLM-Omni `0.28.0+musa`. Attach the
`mate check` / `vllm_collect_env` output to any bug report.

## 6. Environment variables

Set these in the serving shell (or the board service unit):

| Variable | Value | Why |
| --- | --- | --- |
| `MUSA_VISIBLE_DEVICES` | `0` (or your device list) | Authoritative device list for the MUSA plug-in |
| `VLLM_WORKER_MULTIPROC_METHOD` | `spawn` | Required multiprocessing start method on this stack |
| `VLLM_PLUGINS` | `musa,musa_custom_ops` | Load the MUSA platform plugin and custom ops |
| `VLLM_OMNI_SNAKE_TRITON` | `0` | Keep the Triton SnakeBeta kernel on the eager path |
| `LD_LIBRARY_PATH` (optional) | `<bundle>/wheel/libs` | Newer `libstdc++` for older board images |

## 7. Next steps

* Serve Qwen3-TTS VoiceDesign with the validated config: [`MODELS.md`](MODELS.md)
* Understand the nine board patches: [`PATCHES.md`](PATCHES.md)
* Rebuild the wheels from source: [`BUILD.md`](BUILD.md)

## Troubleshooting

| Symptom | Cause / fix |
| --- | --- |
| `No matching distribution found` | A dependency escaped the wheelhouse; run with `--no-index --find-links wheel -c constraints312.txt` |
| pip tries to download torch / CUDA packages | `--no-index` is missing, or `constraints312.txt` was not passed |
| `ImportError: GLIBCXX_3.4.x` | Add `wheel/libs` to `LD_LIBRARY_PATH` (step 3) |
| `requires-python ==3.10.*` for vLLM-MUSA | Old wheelhouse; v0.1.0 is Python 3.12 (`cp312`) |
| `ImportError: cannot import name 'musa_platform_plugin'` | `vllm_musa` wheel missing/shadowed (`pip show vllm-musa`) |
| `Triton Error [MUSA]: invalid argument` | Missing `patches/vllm/0001` when running from source; the shipped wheels already contain it |
| `EngineDeadError` during start-up | KV cache too large for 16 GiB unified memory; use the committed low-memory deploy config |
| Qwen3.5 GDN / TileLang warnings | Expected when TileLang is absent; see `patches/vllm_musa/0001-0002` |
