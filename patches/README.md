# Patch inventory

Every patch in this directory is a plain unified diff (`git format-patch`
style) generated against a **specific upstream revision** and stored with a
`-p1`-applicable `a/… b/…` prefix. The tables below record the target source
tree, the revision the patch was generated against, and whether the patch
still applies to the source snapshots distributed with this repository.

## Directory layout

| Directory | Target source tree | Patch root (`cwd` for `-p1`) |
| --- | --- | --- |
| `patches/mate/` | [MooreThreads/mate](https://github.com/MooreThreads/mate) | `mate/` (repository root) |
| `patches/vllm/` | [vllm-project/vllm](https://github.com/vllm-project/vllm), vendored as `vllm-musa/third_party/vllm` | `third_party/vllm/` (vLLM repository root) |
| `patches/vllm_omni/` | [vllm-project/vllm-omni](https://github.com/vllm-project/vllm-omni) | `vllm-omni/` (repository root) |

## Patch list

| Patch | Target | Generated against | Why it exists | Applies to the bundled snapshot |
| --- | --- | --- | --- | --- |
| `mate/0001-mha-interface-mutlass-backend.patch` | `mate/mha_interface.py` | MATE `v0.2.7` | M1000 MQ50 is an **MP22** board; MATE's `mubin` attention backend requires **MP31**, so the default backend is pinned to `mutlass` | Already applied |
| `vllm/0001-triton-attn-musa-native-kv-cache.patch` | `vllm/v1/attention/backends/triton_attn.py` | vLLM `v0.28.0` | The Triton reshape-and-cache kernel is rejected by the MUSA driver on MP22 (`Triton Error [MUSA]: invalid argument`); route through `vllm_musa`'s native `reshape_and_cache_flash` | Already applied |
| `vllm_omni/0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch` | `vllm_omni/model_executor/models/qwen3_tts/qwen3_tts_code2wav.py` | vLLM-Omni `v0.28.0` | Draining the mmap-backed talker checkpoint generator reads the whole 3.57 GiB checkpoint and evicts resident talker pages on a 16 GiB board; close the iterator instead | Needs `v0.28.0` checkout (see below) |
| `vllm_omni/0002-qwen3-code-predictor-enforce-eager.patch` | `vllm_omni/model_executor/models/common/qwen3_code_predictor.py` | vLLM-Omni `v0.28.0` | Honour `--enforce-eager` for the code predictor so a second Dynamo/Inductor working set does not push the engine into OOM | Needs `v0.28.0` checkout |
| `vllm_omni/0003-snake-activation-tl-and-eager-env.patch` | `vllm_omni/model_executor/models/common/snake_activation.py` | vLLM-Omni `v0.28.0` | The JIT kernel resolves `tl` from module globals; import it at module level and add the `VLLM_OMNI_SNAKE_TRITON=0` escape hatch to keep the Triton compiler out of memory | Needs `v0.28.0` checkout |

### A note on the vLLM-Omni patches

The vLLM-Omni snapshot distributed here is a full upstream clone whose working
tree is at `main` (`ee3c7f9475e8a4f38012e1edad1eaa70953ed833`). The three
`vllm_omni` patches were generated against the **`v0.28.0` tag** — the pre-image
blob hashes in the patch headers (`87df87889`, `3a47e2912`, `f50e27674`) match
the `v0.28.0` tree exactly. The clone ships the complete history, so the
reproducible recipe is:

```bash
git -C vllm-omni checkout v0.28.0          # tag is present in the bundled clone
./scripts/apply_patches.sh --src-dir ./src --check
```

`scripts/apply_patches.sh` performs the checkout automatically when it detects a
git repository, then applies the patches in numeric order. Against the `main`
working tree, `0003` happens to apply because the file is unchanged, while
`0001`/`0002` need a rebase (the surrounding code moved between `v0.28.0` and
`main`). Rebase only if you intentionally build from `main`; the shipped wheel
corresponds to `v0.28.0` + these patches.

## Verification

```bash
# Report which patches apply / are already applied (read-only)
./scripts/apply_patches.sh --src-dir ./src --check

# Apply everything that is missing
./scripts/apply_patches.sh --src-dir ./src
```

The script is idempotent: a patch that is already present is detected with
`git apply --reverse --check` and skipped.

## Conventions for new patches

1. Generate with `git format-patch` (or `git diff`) inside the *target*
   repository so that the `a/… b/…` prefixes stay `-p1`-applicable.
2. Keep one logical fix per patch and start the subject with the affected
   subsystem (`qwen3-tts-…`, `triton-attn-…`, …).
3. Add a short paragraph in the commit message that explains the hardware
   constraint (board revision, driver version, memory budget) that motivates
   the change.
4. Validate with `./scripts/apply_patches.sh --check` before opening a PR.
