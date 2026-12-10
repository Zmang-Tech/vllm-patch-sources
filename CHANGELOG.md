# Changelog

All notable changes to this repository are documented here. The version scheme
is `vllm-m1000-soc-patch-v<major>.<minor>.<patch>`.

## [vllm-m1000-soc-patch-v0.0.2] — 2026-12-10

Refreshed artifact release: all four wheels and all three source snapshots were
rebuilt from the updated vendor sources. Board patches, model configuration and
hardware scope are unchanged.

### Changed

* Rebuilt `mate`, `vllm`, `vllm_musa` and `vllm_omni` wheels; distribution
  versions are unchanged, SHA-256 values are new (`wheel/SHA256SUMS`).
* `source_codes/vllm-omni-v028.tar.gz` is now a pre-patched vLLM-Omni `v0.28.0`
  worktree (`0.28.0+musa`, ~36 MB) instead of a `main`-branch clone, so the
  three `vllm_omni` patches are part of the archive.
* Refreshed `mate.tar.gz` and `vllm-musa-v028.tar.gz`; pins are unchanged
  (MATE `v0.2.7`, vendored vLLM `v0.28.0` at `2cf0a6915`).
* `scripts/apply_patches.sh` handles the new `vllm-omni-v028/` layout and the
  inert vLLM-Omni `git worktree` gitfile; the bundled snapshots report all five
  patches as already applied.
* `source_codes/README.md`, `wheel/README.md`, `SHA256SUMS`, README tables and
  release documentation updated for the new artifacts.
* CI resolves the bundle version from the newest `docs/releases/v*.md` instead
  of a hard-coded version.

## [vllm-m1000-soc-patch-v0.0.1] — 2026-12-09

First tagged release for Moore Threads M1000 SoC (MP22, 16 GiB unified memory)
boards.

### Added

* Prebuilt wheels for MUSA `aarch64` / CPython 3.10: MATE `0.2.7`, vLLM
  `0.28.1.dev0+g2cf0a6915` (empty target), vLLM-MUSA `0.1.28`, vLLM-Omni
  `0.28.0+musa`, with `wheel/SHA256SUMS`.
* Board patches:
  * `patches/mate/0001-mha-interface-mutlass-backend.patch` — pin MATE attention
    to `mutlass` because `mubin` needs MP31 while the M1000 MQ50 is MP22.
  * `patches/vllm/0001-triton-attn-musa-native-kv-cache.patch` — route KV-cache
    reshape to the native MUSA op; the Triton kernel is rejected on MP22.
  * `patches/vllm_omni/0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch` —
    stop draining the 3.57 GiB talker checkpoint while loading the decoder.
  * `patches/vllm_omni/0002-qwen3-code-predictor-enforce-eager.patch` — honour
    `--enforce-eager` for the code predictor.
  * `patches/vllm_omni/0003-snake-activation-tl-and-eager-env.patch` — module
    level `triton.language` import and `VLLM_OMNI_SNAKE_TRITON=0` opt-out.
* Source snapshot documentation and `source_codes/SHA256SUMS`; the archives
  themselves are published as release assets.
* Validate Qwen3-TTS VoiceDesign deployment recipe (`models/configs/`) with a
  measured run on the board (13.44 s of 24 kHz audio in a 102.4 s first request).
* Bilingual README (`README.md`, `README.zh-CN.md`), plus install, patch, model,
  build and release guides under `docs/`.
* Automation: `scripts/fetch_sources.sh`, `scripts/apply_patches.sh`,
  `scripts/build_wheels.sh`, `scripts/validate_repo.py`,
  `scripts/package_release.py`, `scripts/publish_release.py`.
* CI workflows: validation (`ci.yml`), tag-driven release (`release.yml`) and
  manual source/patch verification (`verify-sources.yml`).
