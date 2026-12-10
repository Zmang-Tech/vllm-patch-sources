# Offline wheelhouse (Python 3.12 / MUSA 5.2.1 / aarch64)

`wheel/` is a complete **offline wheelhouse** for the M1000 board: 206 wheels plus
two runtime libraries (`wheel/libs/`), 907,316,270 bytes (865.3 MiB) in total. It
lets a board with no internet access install the whole stack with
`pip --no-index --find-links wheel`.

The wheel binaries are tracked with **Git LFS** (`wheel/*.whl`,
`wheel/libs/*`): a plain `git clone` contains only LFS pointers, and
`git lfs pull --include="wheel/**"` materialises the 865 MiB wheelhouse. For
offline board provisioning, the release tag bundle
`vllm-m1000-soc-patch-v0.1.1.zip` already contains the materialised files.

* [`SHA256SUMS`](SHA256SUMS) is the tracked manifest of every file
  (`sha256  path`, paths relative to `wheel/`);
* [`docs/INSTALL.md`](../docs/INSTALL.md) is the offline install procedure.

Release `vllm-m1000-soc-patch-v0.1.1` rebuilds three wheels from the refreshed
vendor sources: `mate`, `vllm` and `vllm_musa`. Distribution versions are
unchanged; the SHA-256 values of those three wheels are new.

## Stack captured by the wheelhouse

| Component | Version | Wheel |
| --- | --- | --- |
| Python | CPython 3.12 | — |
| MUSA runtime | 5.2.1 (MP22) | — |
| PyTorch | `2.11.0.post1+musa5.2.1mp22` | `torch-2.11.0.post1+musa5.2.1mp22-cp312-cp312-linux_aarch64.whl` (80.2 MB) |
| torch_musa | `2.11.0.post1+musa5.2.1mp22` | `torch_musa-…` (155.7 MB) |
| torchvision | `0.26.0.post1+musa5.2.1mp22` | `torchvision-…` |
| torchaudio | `2.11.0+musa5.2.1mp22` | `torchaudio-…` |
| triton_musa | `3.2.0+musa5.2.1` | `triton_musa-…` (160.8 MB) |
| vLLM | `0.28.1.dev0+g2cf0a6915.d20261210.empty` | `vllm-0.28.1.dev0+g2cf0a6915.d20261210.empty-cp312-cp312-linux_aarch64.whl` (9,154,597 bytes) |
| vLLM-MUSA | `0.1.28` | `vllm_musa-0.1.28-cp312-cp312-linux_aarch64.whl` (11,225,165 bytes) |
| vLLM-Omni | `0.28.0+musa` | `vllm_omni-0.28.0+musa-py3-none-any.whl` (6,928,328 bytes) |
| MATE | `0.2.7` | `mate-0.2.7-py3-none-any.whl` (1,794,911 bytes) + pre-generated kernels `mate_mubin-0.2.7-py3-none-any.whl` |
| MUSA wrappers | `0.2.7+musa` | `flash_attn_3`, `flash_mla`, `flashinfer_python`, `sageattention`, `deep_gemm` |

Everything listed as a dependency in [`requirements312.txt`](../requirements312.txt)
is present in the wheelhouse; the torch/MUSA stack is pinned by
[`constraints312.txt`](../constraints312.txt). Verified: all 79 requirement
packages resolve from `wheel/` with `--no-index`.

`wheel/libs/` contains a newer `libstdc++` (`libstdc++.so.6` /
`libstdc++.so.6.0.34`, 20.1 MB each) for board images whose system libstdc++ is
too old for the MUSA wheels; see [`docs/INSTALL.md`](../docs/INSTALL.md) for the
optional `LD_LIBRARY_PATH` setup.

## Install

Follow [`docs/INSTALL.md`](../docs/INSTALL.md). Short version, from an unpacked
release bundle:

```bash
python3.12 -m pip install --no-index --find-links wheel \
  -c constraints312.txt \
  torch==2.11.0.post1+musa5.2.1mp22 \
  torch_musa==2.11.0.post1+musa5.2.1mp22 \
  torchvision==0.26.0.post1+musa5.2.1mp22 \
  torchaudio==2.11.0+musa5.2.1mp22
python3.12 -m pip install --no-index --find-links wheel -c constraints312.txt -r requirements312.txt
python3.12 -m pip install --no-index --find-links wheel --no-deps \
  mate-0.2.7-py3-none-any.whl mate_mubin-0.2.7-py3-none-any.whl \
  vllm-0.28.1.dev0+*.whl vllm_musa-0.1.28-*.whl vllm_omni-0.28.0+musa-py3-none-any.whl
```

## Verify the wheelhouse

```bash
cd wheel
sha256sum -c SHA256SUMS
```

The manifest covers all 206 wheels and `libs/libstdc++.so.6{,0.34}`. Files are
architecture-specific (`aarch64`) and Python 3.12 (`cp312`) or pure Python
(`py3-none-any`); they cannot be installed on x86_64 hosts. CI validates the
manifest and the LFS configuration; runtime validation happens on the board per
[`docs/MODELS.md`](../docs/MODELS.md).
