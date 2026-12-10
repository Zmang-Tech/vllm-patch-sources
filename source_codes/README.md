# Source snapshots

This directory documents the vendor source trees used to build the wheels in
[`wheel/`](../wheel). The archives themselves are **not committed to git**: they
are large and GitHub rejects files above 100 MiB, so they are attached to the
release tag as assets instead — see [`docs/RELEASE.md`](../docs/RELEASE.md).

Release `vllm-m1000-soc-patch-v0.1.0` keeps the three vendor source snapshots
unchanged from the previous release line (identical `SHA256SUMS`); the release
changed the wheelhouse to the Python 3.12 / MUSA 5.2.1 stack. The vLLM-Omni
archive is a **patched `v0.28.0` worktree snapshot** (version `0.28.0+musa`, no
git history). The MATE and vLLM-MUSA archives are refreshed copies of the same
pinned revisions with `patches/vllm_musa/0001` and `0002` already present
upstream; `patches/vllm_musa/0003` and `patches/vllm_omni/0004` are applied by
`scripts/apply_patches.sh`.

| Archive | Size (bytes) | SHA-256 | Contents |
| --- | ---: | --- | --- |
| `mate.tar.gz` | 11,547,118 | `4566e35a62c4b5152733a566d37a7737d805aa7ecf73d4ae9782ad804f2796d4` | MATE `v0.2.7` checkout (patched) |
| `vllm-musa-v028.tar.gz` | 138,607,950 | `881c18a61e7f4415f4ca7368d5df8cf5a44b65afdcf42ba82112ec4ed570a7bb` | `vllm-musa` `v0.28.0-dev` tree with vendored `third_party/vllm` (`v0.28.0`, patched) |
| `vllm-omni-v028.tar.gz` | 36,417,346 | `03cf0a7868313c086499002f7ab369ae63c3ecb0d96115ae82ac95e72d5b43dd` | `vllm-omni` `v0.28.0` worktree, already carrying `patches/vllm_omni/0001–0003` (version `0.28.0+musa`) |

The same values live in [`SHA256SUMS`](SHA256SUMS). Download and verify with:

```bash
./scripts/fetch_sources.sh              # downloads the three archives for the current release
./scripts/fetch_sources.sh --verify-only
```

## Provenance

| Archive | Upstream | Revision |
| --- | --- | --- |
| `mate.tar.gz` | <https://github.com/MooreThreads/mate> | tag `v0.2.7` (`e5d73e914fcb30aab915a12fae146d9d26357908`) + `patches/mate/0001` |
| `vllm-musa-v028.tar.gz` | <https://github.com/MooreThreads/vllm-musa> | branch `v0.28.0-dev`; vendored vLLM tag `v0.28.0` (`2cf0a6915ce544dc493a0990f2ea38d81601128a`) + `patches/vllm/0001` |
| `vllm-omni-v028.tar.gz` | <https://github.com/vllm-project/vllm-omni> | tag `v0.28.0` (`eb11446b7f2e30ca582f8aff3afe12e9a2e66f6c`) + `patches/vllm_omni/0001–0003`; `_version.py` reports `0.28.0+musa` |

The three `vllm_omni` patches are part of the snapshot (the patched files match
the post-image blob hashes in the patch headers: `87df87889…`→`6f017aa9e`,
`3a47e2912…`→`fba56c064`, `f50e27674…`→`79965af2e`). The `.git` entry in the vLLM-Omni archive is an inert `git worktree` gitfile
(`gitdir: /root/Qwen3_TTS_Test/…/worktrees/vllm-omni-v028`); there is no history
to check out. `scripts/apply_patches.sh` moves such inert gitfiles aside while it
runs (and restores them), verifies the seven pre-applied patches and applies the
two newer ones (`vllm_musa/0003`, `vllm_omni/0004`).

Pinned MUSA stack for this branch (from `vllm-musa`):

* PyTorch / `torch_musa` `2.11.0.post2` (MUSA `5.2.0`)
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
./scripts/apply_patches.sh --src-dir ./src --check   # report; two patches still apply
./scripts/apply_patches.sh --src-dir ./src           # apply vllm_musa/0003 + vllm_omni/0004
```

Then follow [`docs/BUILD.md`](../docs/BUILD.md) to rebuild the wheels.
