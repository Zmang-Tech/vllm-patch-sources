# Source snapshots

This directory documents the vendor source trees used to build the wheels in
[`wheel/`](../wheel). The archives themselves are **not committed to git**: they
are large and GitHub rejects files above 100 MiB, so they are attached to the
release tag as assets instead — see [`docs/RELEASE.md`](../docs/RELEASE.md).

Release `vllm-m1000-soc-patch-v0.1.1` refreshes all three snapshots. They now
carry **all nine board patches** already applied (including the Python 3.12 and
`StrEnum` fixes that previous snapshots still required
`scripts/apply_patches.sh` to add). The vLLM-Omni archive remains a patched
`v0.28.0` worktree snapshot (version `0.28.0+musa`, no usable git history) and
the vLLM-MUSA archive now also contains the CPython 3.12 build tree used to
produce the updated wheels.

| Archive | Size (bytes) | SHA-256 | Contents |
| --- | ---: | --- | --- |
| `mate.tar.gz` | 11,547,904 | `d42744d175d06d3c150fed8ee8af09bcb27c24492128a79e3edc80c68b6ef7b2` | MATE `v0.2.7` checkout (patches applied) |
| `vllm-musa-v028.tar.gz` | 185,833,857 | `bbfef2dec13f1e1b118982502040a69ff1976add54f4c552704b179d992d465a` | `vllm-musa` `v0.28.0-dev` tree with vendored `third_party/vllm` (`v0.28.0`, patched) and the CPython 3.10/3.12 build trees |
| `vllm-omni-v028.tar.gz` | 36,443,048 | `2831d88c8fa68c42ef5a99b70e12cb60e0e0810267e581eb1e4108bea761ba08` | `vllm-omni` `v0.28.0` worktree, all `patches/vllm_omni/0001–0004` applied (version `0.28.0+musa`) |

The same values live in [`SHA256SUMS`](SHA256SUMS). Download and verify with:

```bash
./scripts/fetch_sources.sh              # downloads the three archives for the current release
./scripts/fetch_sources.sh --verify-only
```

## Provenance

| Archive | Upstream | Revision |
| --- | --- | --- |
| `mate.tar.gz` | <https://github.com/MooreThreads/mate> | tag `v0.2.7` (`e5d73e914fcb30aab915a12fae146d9d26357908`) + `patches/mate/0001` |
| `vllm-musa-v028.tar.gz` | <https://github.com/MooreThreads/vllm-musa> | branch `v0.28.0-dev`; vendored vLLM tag `v0.28.0` (`2cf0a6915ce544dc493a0990f2ea38d81601128a`) + `patches/vllm/0001` and `patches/vllm_musa/0001–0003` |
| `vllm-omni-v028.tar.gz` | <https://github.com/vllm-project/vllm-omni> | tag `v0.28.0` (`eb11446b7f2e30ca582f8aff3afe12e9a2e66f6c`) + `patches/vllm_omni/0001–0004`; `_version.py` reports `0.28.0+musa` |

The `vllm_omni` patched files match the post-image blob hashes in the patch
headers (`87df87889…`→`6f017aa9e`, `3a47e2912…`→`fba56c064`,
`f50e27674…`→`79965af2e`). The MATE patch is visible in
`mate/mha_interface.py` (`backend="mutlass"`), the vLLM patch in
`vllm/v1/attention/backends/triton_attn.py`, and the vLLM-MUSA patches in
`pyproject.toml` (`requires-python = ">=3.10,<3.13"`) and the optional-TileLang
imports.

The `.git` entry in the vLLM-MUSA and vLLM-Omni archives is an inert
`git worktree` gitfile (`gitdir: /root/Qwen3_TTS_Test/…`); there is no history to
check out. `scripts/apply_patches.sh` moves such inert gitfiles aside while it
runs (and restores them), reports every patch as already applied and is safe to
re-run.

Pinned MUSA stack for this branch (from `vllm-musa`):

* PyTorch / `torch_musa` `2.11.0.post1+musa5.2.1mp22` (MUSA `5.2.1`, MP22)
* MATE `0.2.7`
* `torchada` `0.1.95`

## Extraction

The archives extract to one top-level directory each:

```text
src/
├── mate/                                  # MATE repo root (contains mate/ package)
├── vllm-musa-v028/
│   ├── third_party/vllm/                  # vLLM repo root (patched)
│   └── …
└── vllm-omni-v028/                        # vLLM-Omni repo root (patched v0.28.0)
```

Verify the patched state offline:

```bash
./scripts/fetch_sources.sh --extract ./src
./scripts/apply_patches.sh --src-dir ./src --check   # expect all nine patches "already applied"
```

Then follow [`docs/BUILD.md`](../docs/BUILD.md) to rebuild the wheels.
