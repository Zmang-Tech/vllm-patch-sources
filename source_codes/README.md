# Source snapshots

This directory documents the vendor source trees used to build the wheels in
[`wheel/`](../wheel). The archives themselves are **not committed to git**: they
total ~628 MiB and GitHub rejects files above 100 MiB. They are attached to the
release tag as assets instead — see [`docs/RELEASE.md`](../docs/RELEASE.md).

| Archive | Size (bytes) | SHA-256 | Contents |
| --- | ---: | --- | --- |
| `mate.tar.gz` | 11,546,573 | `2c1ecb28d56012441e675cf66267ef1a22b2a84c41a02b7adbe86909a5d0ca76` | MATE `v0.2.7` checkout (patched) |
| `vllm-musa-v028.tar.gz` | 138,448,111 | `038ab519ce038cec7663e0724b8926fc4589d9b7c40ebde0f0a5b740c0498040` | `vllm-musa` `v0.28.0-dev` tree with vendored `third_party/vllm` (`v0.28.0`, patched) |
| `vllm-omni-v028.tar.gz` | 478,110,841 | `f41ce2e8fdbd3b347c1b7a8346c8a8a5967aea987f0164eb2c625144758fa880` | `vllm-omni` full clone, `main` working tree at `ee3c7f947` |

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
| `vllm-omni-v028.tar.gz` | <https://github.com/vllm-project/vllm-omni> | full clone; working tree `main` at `ee3c7f9475e8a4f38012e1edad1eaa70953ed833`; shipped wheel = tag `v0.28.0` (`eb11446b7f2e30ca582f8aff3afe12e9a2e66f6c`) + `patches/vllm_omni/0001–0003` |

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
│   ├── dist/vllm_musa-0.1.28-cp310-cp310-linux_aarch64.whl
│   └── …
└── vllm-omni/                             # vLLM-Omni repo root (full git history)
```

Reproduce the patched trees offline (the script is idempotent and detects
already-applied patches):

```bash
./scripts/fetch_sources.sh --extract ./src
./scripts/apply_patches.sh --src-dir ./src --check
```

Then follow [`docs/BUILD.md`](../docs/BUILD.md) to rebuild the wheels.
