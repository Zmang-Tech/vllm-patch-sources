# Prebuilt wheels for M1000 (MUSA, aarch64, Python 3.10)

All four wheels are built for the **MUSA aarch64 / CPython 3.10** stack of the
M1000 board and are committed here so that the tag archive
`vllm-m1000-soc-patch-v0.0.1.zip` contains the complete artifact set. The same
files are also attached to the GitHub release.

| Wheel | Version | Tag compatibility | SHA-256 |
| --- | --- | --- | --- |
| `mate-0.2.7-py3-none-any.whl` | `0.2.7` | pure Python (`py3-none-any`) | `ea6f63044574d4a9a48e63ba556c9ad84c6d537d11be0669442138a9c560bff0` |
| `vllm-0.28.1.dev0+g2cf0a6915.d20261209.empty-cp310-cp310-linux_aarch64.whl` | `0.28.1.dev0+g2cf0a6915.d20261209.empty` | `cp310` / `linux_aarch64` | `be242aca0e60286cc3ef3c3db6529dd62004860a39d5b7e68a02cf79644c775d` |
| `vllm_musa-0.1.28-cp310-cp310-linux_aarch64.whl` | `0.1.28` | `cp310` / `linux_aarch64` | `ae1488a9cf32ec6376de29b812ef864b3c1cc64977973fabd496ec8858f48926` |
| `vllm_omni-0.28.0+musa-py3-none-any.whl` | `0.28.0+musa` | pure Python (`py3-none-any`) | `808fab62e018ea0f3b9130cba0d31dfde80a221dca6df94cfaca9e9a3515ee6d` |

`wheel/SHA256SUMS` is the machine-readable copy of this table.

## Install order

The board image already provides the MUSA PyTorch stack (`torch` / `torch_musa`
`2.11.0.post2`, MUSA 5.2.0). Install the wheels with `--no-deps` so pip never
resolves a CUDA or CPU build of PyTorch from the public index:

```bash
python -m pip install --no-deps ./wheel/mate-0.2.7-py3-none-any.whl
python -m pip install --no-deps ./wheel/vllm-0.28.1.dev0+*.whl
python -m pip install --no-deps ./wheel/vllm_musa-0.1.28-*.whl
python -m pip install --no-deps ./wheel/vllm_omni-0.28.0+musa-py3-none-any.whl
```

Then verify the plug-in is discoverable:

```bash
python -c "from vllm_musa import musa_platform_plugin; print('MUSA plugin loaded')"
python -c "import vllm, vllm_omni; print(vllm.__version__, vllm_omni.__version__)"
```

## Verify the archives

```bash
cd wheel && sha256sum -c SHA256SUMS
python -m zipfile -t *.whl          # archive integrity (one file at a time)
```

The `.so` files inside `vllm_musa-0.1.28-*` are MUSA/aarch64 binaries; they
cannot be imported on x86_64 development machines. CI only checks their
metadata and archive integrity, not runtime behaviour — runtime validation
happens on the board (see [`docs/MODELS.md`](../docs/MODELS.md)).
