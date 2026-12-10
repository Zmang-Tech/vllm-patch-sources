# Changelog

All notable changes to this repository are documented here. The version scheme
is `vllm-m1000-soc-patch-v<major>.<minor>.<patch>`.

## [vllm-m1000-soc-patch-v0.1.1] — 2026-12-10

Artifact refresh release: updated offline wheelhouse and refreshed vendor source
snapshots.

### Changed

* Rebuilt three wheels from the refreshed sources with new SHA-256 values:
  `mate-0.2.7` (1,794,911 bytes), `vllm-0.28.1.dev0+…d20261210.empty`
  (9,154,597 bytes) and `vllm_musa-0.1.28` (11,225,165 bytes). The remaining 203
  wheels and `wheel/libs/` are unchanged; the wheelhouse totals 907,316,270 bytes.
* Refreshed all three source snapshots; they now carry **all nine board patches
  pre-applied** (`source_codes/SHA256SUMS` updated). The vLLM-MUSA archive now
  also contains the CPython 3.12 build tree used for the updated wheels.
* Patch status documentation now reports every patch as already applied in the
  snapshots; release references moved to `v0.1.1`.

### Added

* `docs/releases/v0.1.1.md` release notes; `docs/releases/v0.1.0.md` kept as
  history for the still-available `v0.1.0` tag.

### Unchanged

* `requirements312.txt`, `constraints312.txt`, the patch diffs, the model deploy
  configs and the Python 3.12 / MUSA 5.2.1 (MP22) stack versions.

## [vllm-m1000-soc-patch-v0.1.0] — 2026-12-10

Consolidated release. The repository was rebuilt around a complete offline
Python 3.12 / MUSA 5.2.1 wheelhouse; the earlier `v0.0.1` / `v0.0.2` tags and
releases were removed.

### Added

* **Offline wheelhouse**: 206 wheels + `wheel/libs/` (865.3 MiB) covering
  PyTorch `2.11.0.post1+musa5.2.1mp22`, `torch_musa`, `torchvision`,
  `torchaudio`, `triton_musa 3.2.0+musa5.2.1`, vLLM (cp312), vLLM-MUSA (cp312),
  vLLM-Omni `0.28.0+musa`, MATE `0.2.7` / `mate_mubin`, the MUSA wrapper
  packages and all 79 packages in `requirements312.txt`. The binary wheels are
  tracked with **Git LFS** (`wheel/*.whl`, `wheel/libs/`) and are also shipped
  materialised in the release tag bundle.
* `requirements312.txt` and `constraints312.txt` for the Python 3.12 /
  MUSA 5.2.1 (MP22) stack.
* `musa_sdk/` clang compatibility shim (`new`, `crt/host_defines.h`) used for
  building MUSA kernels from source.
* Three `patches/vllm_musa` patches (optional TileLang GDN import,
  optional-TileLang custom-op preload, Python 3.12 `requires-python`) and
  `patches/vllm_omni/0004` (Python 3.10 `StrEnum` fallback) — nine patches in
  four groups in total.
* `scripts/package_tag_bundle.py` builds the full release tag bundle (repository
  + wheelhouse); `publish_release.py --extra` uploads additional release assets.
* `wheel/README.md` and a tracked `wheel/SHA256SUMS` manifest for the wheelhouse;
  `docs/BUILD.md` and `docs/INSTALL.md` document the offline build/install flows.

### Changed

* `scripts/apply_patches.sh` handles the new `patches/vllm_musa` group, the
  inert vLLM-MUSA / vLLM-Omni worktree gitfiles, and sets
  `GIT_CEILING_DIRECTORIES` so `git apply` does not get confused by the outer
  repository when sources are extracted under `./src`.
* `scripts/validate_repo.py` validates the 208-entry wheelhouse manifest and the
  key wheel metadata instead of the previous four committed wheels.
* CI now resolves the bundle version from the newest `docs/releases/v*.md`; the
  release workflow uploads the repo bundle, checksums and manifests, leaving the
  full wheelhouse and source archives to `publish_release.py`.

### Removed

* The CPython 3.10 wheels and the `v0.0.1` / `v0.0.2` tags and releases.
* Plain-git wheel binaries (two files exceed GitHub's 100 MiB limit); the
  wheelhouse is now tracked through Git LFS and shipped in the tag bundle.

### Unchanged

* The three vendor source snapshots (`source_codes/SHA256SUMS` hashes are
  identical to the previous release line).
* The nine board fixes themselves and the validated Qwen3-TTS VoiceDesign
  deployment configuration under `models/`.
