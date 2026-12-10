# Patch reference

The five patches in [`patches/`](../patches/README.md) are the complete delta
between the pinned upstream revisions and the wheels shipped in
`vllm-m1000-soc-patch-v0.0.2`. They are required for the M1000 MQ50 board
(MP22, 16 GiB unified memory); do not drop them when rebasing.

## Quick status report

```bash
./scripts/fetch_sources.sh --extract ./src
./scripts/apply_patches.sh --src-dir ./src --check
```

Expected output for a fresh extraction of the bundled snapshots (all five
patches are already applied; the vLLM-Omni snapshot is a pre-patched `v0.28.0`
worktree whose inert `.git` gitfile the script moves aside while it runs):

```text
== mate -> mate
  [skip] 0001-mha-interface-mutlass-backend.patch (already applied)

== vllm -> vllm-musa-v028/third_party/vllm
  [skip] 0001-triton-attn-musa-native-kv-cache.patch (already applied)

== vllm_omni -> vllm-omni-v028
[info] ignoring inert git worktree file …/vllm-omni-v028/.git (gitdir: /root/Qwen3_TTS_Test/…)
[info] …/vllm-omni-v028 is not a git repository; using the working tree as-is
  [skip] 0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch (already applied)
  [skip] 0002-qwen3-code-predictor-enforce-eager.patch (already applied)
  [skip] 0003-snake-activation-tl-and-eager-env.patch (already applied)

RESULT: OK (all patches apply to, or are already present in, the sources)
```

The snapshots intentionally ship already patched, so `--check` reports
“already applied” for all five patches. `apply_patches.sh` only changes files
when it is pointed at a pristine tree (for example a fresh upstream checkout of
vLLM-Omni `v0.28.0`); it is idempotent and restores the inert vLLM-Omni
gitfile when it exits.

## 1. `mate/0001-mha-interface-mutlass-backend.patch`

| Field | Value |
| --- | --- |
| Target | `MATE`, file `mate/mha_interface.py` (two signatures) |
| Base | MATE `v0.2.7` (`e5d73e914fcb30aab915a12fae146d9d26357908`) |
| Change | Default `backend` argument `"auto"` → `"mutlass"` |

**Why:** On MP22 silicon (M1000 MQ50) the MATE `mubin` FMHA backend is not
supported — `mubin` requires MP31. With `backend="auto"` the dispatcher picks
`mubin` and attention fails at start-up. Pinning the default to `mutlass` makes
every call site safe without touching callers.

## 2. `vllm/0001-triton-attn-musa-native-kv-cache.patch`

| Field | Value |
| --- | --- |
| Target | `vLLM`, file `vllm/v1/attention/backends/triton_attn.py` |
| Base | vLLM `v0.28.0` (`2cf0a6915ce544dc493a0990f2ea38d81601128a`) |
| Change | Inside `TritonAttentionImpl.reshape_and_cache_flash`, on MUSA, call `vllm_musa`'s native `reshape_and_cache_flash` and return |

**Why:** the Triton reshape-and-cache kernel is compiled into an instruction the
MP22 MUSA driver rejects at runtime (`Triton Error [MUSA]: invalid argument`).
The `vllm_musa` plug-in ships an equivalent native op; routing to it keeps the
`TRITON_ATTN` backend usable for Qwen3-TTS stage 0.

## 3. `vllm_omni/0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch`

| Field | Value |
| --- | --- |
| Target | vLLM-Omni `v0.28.0`, `qwen3_tts_code2wav.py` |
| Change | In `Qwen3TTSCode2Wav.load_weights`, close the primary weights iterator instead of draining it |

**Why:** the primary iterator points at the full talker checkpoint; draining the
mmap-backed safetensors generator reads the whole **3.57 GiB** checkpoint (stage
1 logs a 3.57 GiB read) and evicts the talker's resident pages. On a 16 GiB
shared-memory board that is enough to trigger the kernel OOM killer. Closing the
iterator releases the underlying files without touching the data.

## 4. `vllm_omni/0002-qwen3-code-predictor-enforce-eager.patch`

| Field | Value |
| --- | --- |
| Target | vLLM-Omni `v0.28.0`, `qwen3_code_predictor.py` |
| Change | In `CodePredictorWrapper._setup_compile`, honour `model_config.enforce_eager`: use `self.model.forward`, warm up buckets and return before any `torch.compile` setup |

**Why:** the predictor's `torch.compile` adds a second Dynamo/Inductor working
set on top of the talker. On the 16 GiB board that pushes the engine into OOM.
This mirrors `--enforce-eager` for the predictor without touching the talker.

## 5. `vllm_omni/0003-snake-activation-tl-and-eager-env.patch`

| Field | Value |
| --- | --- |
| Target | vLLM-Omni `v0.28.0`, `snake_activation.py` |
| Change | Import `triton` / `triton.language as tl` at module level (optional import) and gate the Triton path on `VLLM_OMNI_SNAKE_TRITON != "0"` |

**Why:** `_triton_forward` resolves `tl` from the module globals, not from the
local scope of `_init_triton`, so the JIT kernel raised `NameError: tl`. The
module-level import fixes compilation. The env switch is the workaround for
boards that cannot afford the ~1 GiB Triton compiler footprint for a tiny
elementwise op (the validated M1000 run exports `VLLM_OMNI_SNAKE_TRITON=0`).

## Applying / rebasing

```bash
# 1. Extract the release source snapshots
./scripts/fetch_sources.sh --extract ./src

# 2. Check what is missing (read-only)
./scripts/apply_patches.sh --src-dir ./src --check

# 3. Apply
./scripts/apply_patches.sh --src-dir ./src
```

The script detects patches that are already applied (reverse-apply check) and
skips them, so it is safe to re-run. Target `cwd` for manual application:

| Patch group | Run `git apply -p1` from |
| --- | --- |
| `patches/mate/*` | `src/mate/` (MATE repository root) |
| `patches/vllm/*` | `src/vllm-musa-v028/third_party/vllm/` (vLLM repository root) |
| `patches/vllm_omni/*` | `src/vllm-omni-v028/` (vLLM-Omni repository root; patches are already applied in the bundled snapshot) |

For a new board revision or a new upstream release, rebase the patches with
`git format-patch -1 --stdout` from your working tree and keep the same
`a/… b/…` layout. Mention the new hardware constraint in the commit message so
the next engineer knows why the patch cannot be dropped.
