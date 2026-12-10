# Patch inventory

Every patch in this directory is a plain unified diff (`git format-patch` style)
generated against a **specific upstream revision** and stored with a
`-p1`-applicable `a/… b/…` prefix. The tables below record the target source
tree, the revision each patch was generated against, and whether the bundled
source snapshots already contain it.

The release `vllm-m1000-soc-patch-v0.1.0` ships **9 patches** in four groups.
The older groups (`mate`, `vllm`, `vllm_omni/0001–0003`) are pre-applied to the
bundled snapshots; the Python 3.12 / optional-TileLang patches
(`vllm_musa/*`, `vllm_omni/0004`) are applied by `scripts/apply_patches.sh`.

## Directory layout

| Directory | Target source tree | Patch root (`cwd` for `-p1`) |
| --- | --- | --- |
| `patches/mate/` | [MooreThreads/mate](https://github.com/MooreThreads/mate) | `mate/` (repository root) |
| `patches/vllm/` | [vllm-project/vllm](https://github.com/vllm-project/vllm), vendored as `vllm-musa/third_party/vllm` | `third_party/vllm/` (vLLM repository root) |
| `patches/vllm_musa/` | [MooreThreads/vllm-musa](https://github.com/MooreThreads/vllm-musa) plug-in | `vllm-musa-v028/` (repository root) |
| `patches/vllm_omni/` | [vllm-project/vllm-omni](https://github.com/vllm-project/vllm-omni) | `vllm-omni-v028/` (repository root) |

## Patch list

| Patch | Target | Generated against | Why it exists | Already in snapshot |
| --- | --- | --- | --- | --- |
| `mate/0001-mha-interface-mutlass-backend.patch` | `mate/mha_interface.py` | MATE `v0.2.7` | M1000 MQ50 is an **MP22** board; MATE's `mubin` attention backend requires **MP31**, so the default backend is pinned to `mutlass` | Yes |
| `vllm/0001-triton-attn-musa-native-kv-cache.patch` | `vllm/v1/attention/backends/triton_attn.py` | vLLM `v0.28.0` | The Triton reshape-and-cache kernel is rejected by the MUSA driver on MP22 (`Triton Error [MUSA]: invalid argument`); route through `vllm_musa`'s native `reshape_and_cache_flash` | Yes |
| `vllm_musa/0001-gdn-import-optional-tilelang.patch` | `vllm_musa/model_executor/__init__.py` | vLLM-MUSA `v0.28.0-dev` | Qwen3.5 GDN kernels need TileLang; import them optionally so the plug-in loads when TileLang is absent | Yes (already present upstream) |
| `vllm_musa/0002-preload-skip-missing-tilelang.patch` | `vllm_musa/custom_op_modules.py` | vLLM-MUSA `v0.28.0-dev` | Skip the TileLang-backed modules during custom-op preload instead of failing plug-in registration | Yes (already present upstream) |
| `vllm_musa/0003-python312-support.patch` | `pyproject.toml` | vLLM-MUSA `v0.28.0-dev` | `requires-python ==3.10.*` blocks the Python 3.12 stack; relax to `>=3.10,<3.13` | No — applied by script |
| `vllm_omni/0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch` | `vllm_omni/model_executor/models/qwen3_tts/qwen3_tts_code2wav.py` | vLLM-Omni `v0.28.0` | Draining the mmap-backed talker checkpoint generator reads the whole 3.57 GiB checkpoint and evicts resident talker pages on a 16 GiB board; close the iterator instead | Yes |
| `vllm_omni/0002-qwen3-code-predictor-enforce-eager.patch` | `vllm_omni/model_executor/models/common/qwen3_code_predictor.py` | vLLM-Omni `v0.28.0` | Honour `--enforce-eager` for the code predictor so a second Dynamo/Inductor working set does not push the engine into OOM | Yes |
| `vllm_omni/0003-snake-activation-tl-and-eager-env.patch` | `vllm_omni/model_executor/models/common/snake_activation.py` | vLLM-Omni `v0.28.0` | The JIT kernel resolves `tl` from module globals; import it at module level and add the `VLLM_OMNI_SNAKE_TRITON=0` escape hatch | Yes |
| `vllm_omni/0004-python310-strenum-compat.patch` | `vllm_omni/diffusion/data.py` | vLLM-Omni `v0.28.0` | `enum.StrEnum` is Python 3.11+; add a 3.10 fallback so the same snapshot works on both supported interpreters | No — applied by script |

## Notes

* Both vendor archives that are shipped as *git worktrees* (`vllm-musa-v028`,
  `vllm-omni-v028`) contain an inert `.git` gitfile pointing at the build
  machine. `scripts/apply_patches.sh` moves it aside while it runs and restores
  it on exit. It also sets `GIT_CEILING_DIRECTORIES` so the outer repository
  cannot confuse `git apply` when the sources are extracted under `./src`.
* `vllm_musa/0001` and `0002` are kept for reference even though the bundled
  `v0.28.0-dev` snapshot already carries the optional-TileLang logic; the
  script detects that and skips them.
* The `vllm_omni` patches were generated against tag `v0.28.0` (pre-image blob
  hashes `87df87889`, `3a47e2912`, `f50e27674`). If you point the script at a
  real vLLM-Omni git checkout it switches to `v0.28.0` first.

## Verification

Expected output for a fresh extraction of the bundled snapshots (scripts are
read-only here; only the two newer patches are still missing):

```text
== mate -> mate
  [skip] 0001-mha-interface-mutlass-backend.patch (already applied)

== vllm -> vllm-musa-v028/third_party/vllm
  [skip] 0001-triton-attn-musa-native-kv-cache.patch (already applied)

== vllm_musa -> vllm-musa-v028
[info] ignoring inert git worktree file …/.git (gitdir: /root/Qwen3_TTS_Test/…)
  [skip] 0001-gdn-import-optional-tilelang.patch (already applied)
  [skip] 0002-preload-skip-missing-tilelang.patch (already applied)
  [ok]   0003-python312-support.patch (applies cleanly)

== vllm_omni -> vllm-omni-v028
  [skip] 0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch (already applied)
  [skip] 0002-qwen3-code-predictor-enforce-eager.patch (already applied)
  [skip] 0003-snake-activation-tl-and-eager-env.patch (already applied)
  [ok]   0004-python310-strenum-compat.patch (applies cleanly)

RESULT: OK (all patches apply to, or are already present in, the sources)
```

```bash
# read-only report
./scripts/apply_patches.sh --src-dir ./src --check

# apply the missing Python 3.12 / StrEnum patches
./scripts/apply_patches.sh --src-dir ./src
```

The script is idempotent: patches already present are detected with
`git apply --reverse --check` and skipped.

## Conventions for new patches

1. Generate with `git format-patch` (or `git diff`) inside the *target*
   repository so that the `a/… b/…` prefixes stay `-p1`-applicable.
2. Keep one logical fix per patch and start the subject with the affected
   subsystem (`qwen3-tts-…`, `python312-…`, …).
3. Add a short paragraph in the commit message that explains the hardware or
   runtime constraint (board revision, driver version, interpreter) behind it.
4. Validate with `./scripts/apply_patches.sh --check` before opening a PR.
