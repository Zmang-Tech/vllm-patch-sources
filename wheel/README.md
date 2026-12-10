# Prebuilt wheels for M1000 (MUSA, aarch64, Python 3.10)

All four wheels are built for the **MUSA aarch64 / CPython 3.10** stack of the
M1000 board and are committed here so that the tag archive
`vllm-m1000-soc-patch-v0.0.2.zip` contains the complete artifact set. The same
files are also attached to the GitHub release.

Release `vllm-m1000-soc-patch-v0.0.2` rebuilds all four wheels from the updated
vendor sources; the distribution versions are unchanged.

| Wheel | Version | Tag compatibility | Size (bytes) | SHA-256 |
| --- | --- | --- | ---: | --- |
| `mate-0.2.7-py3-none-any.whl` | `0.2.7` | pure Python (`py3-none-any`) | 1,794,891 | `bb75a6bc6e2883428bea4193947dcb2841595516dfabe6ed2fd03d1579dc8616` |
| `vllm-0.28.1.dev0+g2cf0a6915.d20261209.empty-cp310-cp310-linux_aarch64.whl` | `0.28.1.dev0+g2cf0a6915.d20261209.empty` | `cp310` / `linux_aarch64` | 9,154,694 | `31aa63e26951ce64cafb856f3aeb1708ad6b95d7164f194168800769b741d6c6` |
| `vllm_musa-0.1.28-cp310-cp310-linux_aarch64.whl` | `0.1.28` | `cp310` / `linux_aarch64` | 11,225,652 | `439bfc753d45b6b1106445d3d488b289eb298bea2f04abfa636c92645682b894` |
| `vllm_omni-0.28.0+musa-py3-none-any.whl` | `0.28.0+musa` | pure Python (`py3-none-any`) | 6,928,303 | `4b5548195ca7d8da63c99c54c65b150278ac4fb2f8e8a142ed87cf99014430a6` |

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
