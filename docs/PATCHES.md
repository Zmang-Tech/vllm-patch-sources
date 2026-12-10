# Patch reference

The nine patches in [`patches/`](../patches/README.md) are the delta between the
pinned upstream revisions and the wheels shipped in
`vllm-m1000-soc-patch-v0.1.1`. They are required for the M1000 MQ50 board
(MP22, 16 GiB unified memory); do not drop them when rebasing.

| Group | Count | Bundled snapshot state |
| --- | ---: | --- |
| `patches/mate/` | 1 | applied |
| `patches/vllm/` | 1 | applied |
| `patches/vllm_musa/` | 3 | applied |
| `patches/vllm_omni/` | 4 | applied |

## Quick status report

```bash
./scripts/fetch_sources.sh --extract ./src
./scripts/apply_patches.sh --src-dir ./src --check
```

Expected output for a fresh extraction of the bundled snapshots:

```text
== mate -> mate
  [skip] 0001-mha-interface-mutlass-backend.patch (already applied)

== vllm -> vllm-musa-v028/third_party/vllm
  [skip] 0001-triton-attn-musa-native-kv-cache.patch (already applied)

== vllm_musa -> vllm-musa-v028
[info] ignoring inert git worktree file …/vllm-musa-v028/.git (gitdir: /root/Qwen3_TTS_Test/…)
  [skip] 0001-gdn-import-optional-tilelang.patch (already applied)
  [skip] 0002-preload-skip-missing-tilelang.patch (already applied)
  [skip] 0003-python312-support.patch (already applied)

== vllm_omni -> vllm-omni-v028
[info] ignoring inert git worktree file …/vllm-omni-v028/.git (gitdir: /root/Qwen3_TTS_Test/…)
  [skip] 0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch (already applied)
  [skip] 0002-qwen3-code-predictor-enforce-eager.patch (already applied)
  [skip] 0003-snake-activation-tl-and-eager-env.patch (already applied)
  [skip] 0004-python310-strenum-compat.patch (already applied)

RESULT: OK (all patches apply to, or are already present in, the sources)
```

All nine patches are pre-applied in the refreshed snapshots, so `--check`
reports every patch as already applied. `apply_patches.sh` handles the two inert
vLLM-MUSA / vLLM-Omni `git worktree` gitfiles (they point at the build machine)
by moving them aside for the duration of the run, and it sets
`GIT_CEILING_DIRECTORIES` so the outer repository cannot confuse `git apply`.
The script only changes files when pointed at a pristine upstream tree.

## 1. `mate/0001-mha-interface-mutlass-backend.patch`

| Field | Value |
| --- | --- |
| Target | MATE `mate/mha_interface.py` (two signatures) |
| Base | MATE `v0.2.7` (`e5d73e914fcb30aab915a12fae146d9d26357908`) |
| Change | Default `backend` argument `"auto"` → `"mutlass"` |

On MP22 silicon the MATE `mubin` FMHA backend is not supported — `mubin`
requires MP31. With `backend="auto"` the dispatcher picks `mubin` and attention
fails at start-up; pinning the default to `mutlass` makes every call site safe.

## 2. `vllm/0001-triton-attn-musa-native-kv-cache.patch`

| Field | Value |
| --- | --- |
| Target | vLLM `vllm/v1/attention/backends/triton_attn.py` |
| Base | vLLM `v0.28.0` (`2cf0a6915ce544dc493a0990f2ea38d81601128a`) |
| Change | On MUSA, `TritonAttentionImpl.reshape_and_cache_flash` calls `vllm_musa`'s native op and returns |

The Triton reshape-and-cache kernel is rejected by the MP22 MUSA driver
(`Triton Error [MUSA]: invalid argument`). The native `vllm_musa` op keeps the
`TRITON_ATTN` backend usable for Qwen3-TTS stage 0.

## 3. `vllm_musa/0001-gdn-import-optional-tilelang.patch`

| Field | Value |
| --- | --- |
| Target | `vllm_musa/model_executor/__init__.py` |
| Base | vLLM-MUSA `v0.28.0-dev` |
| Change | Import the Qwen3.5 GDN kernels in a `try/except` and log a warning when they fail |

The GDN (linear-attention) kernels require TileLang. The board's Python 3.12
wheelhouse does not ship TileLang, and a hard import would fail the whole
plug-in. The bundled snapshot already carries this change (the patch is kept for
traceability and for rebasing onto a pristine vLLM-MUSA tree).

## 4. `vllm_musa/0002-preload-skip-missing-tilelang.patch`

| Field | Value |
| --- | --- |
| Target | `vllm_musa/custom_op_modules.py` |
| Base | vLLM-MUSA `v0.28.0-dev` |
| Change | Filter the TileLang-backed modules out of `CUSTOM_OP_MODULES` when TileLang is not importable |

Keeps plug-in registration working on an installation without TileLang; the
bundled snapshot already carries this change.

## 5. `vllm_musa/0003-python312-support.patch`

| Field | Value |
| --- | --- |
| Target | `pyproject.toml` |
| Base | vLLM-MUSA `v0.28.0-dev` |
| Change | `requires-python = "==3.10.*"` → `">=3.10,<3.13"` |

The board moved to CPython 3.12; the original pin made the `vllm_musa` wheel
uninstallable. The refreshed snapshot already carries the relaxed pin.

## 6. `vllm_omni/0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch`

| Field | Value |
| --- | --- |
| Target | `vllm_omni/model_executor/models/qwen3_tts/qwen3_tts_code2wav.py` |
| Change | In `Qwen3TTSCode2Wav.load_weights`, close the primary weights iterator instead of draining it |

The primary iterator points at the full talker checkpoint; draining the
mmap-backed safetensors generator reads all **3.57 GiB** of it (stage 1 logs a
3.57 GiB read) and evicts the talker's resident pages. On a 16 GiB board that
triggers the kernel OOM killer. Closing the iterator releases the files without
touching the data.

## 7. `vllm_omni/0002-qwen3-code-predictor-enforce-eager.patch`

| Field | Value |
| --- | --- |
| Target | `vllm_omni/model_executor/models/common/qwen3_code_predictor.py` |
| Change | In `CodePredictorWrapper._setup_compile`, honour `model_config.enforce_eager` and skip `torch.compile` |

The predictor's `torch.compile` adds a second Dynamo/Inductor working set on top
of the talker, which pushes the 16 GiB board into OOM.

## 8. `vllm_omni/0003-snake-activation-tl-and-eager-env.patch`

| Field | Value |
| --- | --- |
| Target | `vllm_omni/model_executor/models/common/snake_activation.py` |
| Change | Module-level optional `triton` / `triton.language as tl` import; gate the Triton path on `VLLM_OMNI_SNAKE_TRITON != "0"` |

`_triton_forward` resolves `tl` from module globals, so the local import raised
`NameError: tl`. The env switch keeps the Triton compiler (~1 GiB footprint) off
the tiny elementwise op — the validated M1000 run exports
`VLLM_OMNI_SNAKE_TRITON=0`.

## 9. `vllm_omni/0004-python310-strenum-compat.patch`

| Field | Value |
| --- | --- |
| Target | `vllm_omni/diffusion/data.py` |
| Change | Replace `from enum import Enum, StrEnum` with an importable fallback class for Python 3.10 |

The snapshot must remain importable on both supported interpreters (3.10 and
3.12); the refreshed vLLM-Omni snapshot already carries the fallback.

## Applying / rebasing

```bash
# 1. Extract the release source snapshots
./scripts/fetch_sources.sh --extract ./src

# 2. Report the patched state (read-only)
./scripts/apply_patches.sh --src-dir ./src --check

# 3. Apply (no-op on the bundled snapshots; applies to pristine trees)
./scripts/apply_patches.sh --src-dir ./src
```

Manual `git apply -p1` roots:

| Patch group | Run `git apply -p1` from |
| --- | --- |
| `patches/mate/*` | `src/mate/` (MATE repository root) |
| `patches/vllm/*` | `src/vllm-musa-v028/third_party/vllm/` (vLLM repository root) |
| `patches/vllm_musa/*` | `src/vllm-musa-v028/` (vLLM-MUSA repository root) |
| `patches/vllm_omni/*` | `src/vllm-omni-v028/` (vLLM-Omni repository root) |

For a new board revision or upstream release, rebase the patches with
`git format-patch -1 --stdout` from your working tree, keep the `a/… b/…` layout
and mention the hardware/runtime constraint in the message.
