# Release process

This repository publishes one artifact set per release tag. The current release
is `vllm-m1000-soc-patch-v0.1.1`.

> The earlier `v0.0.1` / `v0.0.2` tags and releases were **deleted** on
> 2026-12-10 when the repository was rebuilt around the Python 3.12 / MUSA 5.2.1
> offline wheelhouse. `v0.1.0` is the single supported release.

## Naming scheme

| Item | Convention | Current value |
| --- | --- | --- |
| Branch | `vllm-patch-for-mthreads-m1000-soc` | — |
| Release tag | `vllm-m1000-soc-patch-v<major>.<minor>.<patch>` | `vllm-m1000-soc-patch-v0.1.1` |
| Wheelhouse in git | **Git LFS** `wheel/*.whl`, `wheel/libs/` (~865 MiB) | tracked via `.gitattributes` |
| Full tag bundle | `<tag>.zip` (repo + materialised wheelhouse, attached to the release) | `vllm-m1000-soc-patch-v0.1.1.zip` (~866 MiB) |
| Repo bundle | `<tag>-repo.zip` (docs/patches/scripts/manifests) | `vllm-m1000-soc-patch-v0.1.1-repo.zip` |
| Wheelhouse manifest asset | `wheelhouse-SHA256SUMS` (copy of `wheel/SHA256SUMS`) | — |
| Source manifest asset | `source_codes-SHA256SUMS` (copy of `source_codes/SHA256SUMS`) | — |
| Bundle checksums | `<name>.sha256` for both bundles | — |

## Release contents

Committed to the tag (and therefore inside the auto-generated GitHub source
archive; LFS-tracked wheels appear there as pointer files, not binaries):

* `patches/**` — nine board patches + documentation
* `models/configs/**` — validated deploy configs and launch scripts
* `docs/**`, `scripts/**`, `README*.md`, `CHANGELOG.md`, `LICENSE`
* `constraints312.txt`, `requirements312.txt`, `musa_sdk/**`
* `wheel/README.md` and `wheel/SHA256SUMS` (manifest of all 206 wheels + libs)
* `wheel/*.whl` and `wheel/libs/**` — stored in **Git LFS** (865 MiB); materialise
  with `git lfs pull --include="wheel/**"`
* `source_codes/README.md` and `source_codes/SHA256SUMS`

Attached to the GitHub release as assets:

* `vllm-m1000-soc-patch-v0.1.1.zip` — **full tag bundle**: repository + complete
  offline wheelhouse (~866 MiB, built by `scripts/package_tag_bundle.py` from
  the LFS-materialised files)
* `vllm-m1000-soc-patch-v0.1.1.zip.sha256`
* `vllm-m1000-soc-patch-v0.1.1-repo.zip` + `.sha256` (published automatically by
  the release workflow)
* `wheelhouse-SHA256SUMS`, `source_codes-SHA256SUMS`
* the three vendor source archives (`mate.tar.gz`, `vllm-musa-v028.tar.gz`,
  `vllm-omni-v028.tar.gz`, ~186 MiB total) — they exceed GitHub's 100 MiB
  per-file git limit

## Step by step

### 1. Build and validate locally

```bash
python scripts/validate_repo.py
python scripts/package_release.py --version 0.1.0 --outdir dist          # repo bundle
python scripts/package_tag_bundle.py --version 0.1.0 --outdir dist/full  # full tag bundle
```

`validate_repo.py` checks layout, docs links, the wheelhouse manifest (and the
actual files when the wheelhouse is unpacked), key wheel metadata, patch syntax,
YAML configs and shell scripts. `package_tag_bundle.py` streams the ~865 MiB
wheelhouse into `dist/full/<tag>.zip` and writes its SHA-256.

### 2. Commit and tag

```bash
git lfs install --local          # once per checkout; ensures the pre-push hook
# wheel binaries are already LFS pointers in the index after `git add`
git add -A
git commit -m "release: vllm-m1000-soc-patch-v0.1.1"
git push origin vllm-patch-for-mthreads-m1000-soc   # uploads the LFS objects

git tag -a vllm-m1000-soc-patch-v0.1.1 -m "M1000 SoC patch release v0.1.0"
git push origin vllm-m1000-soc-patch-v0.1.1
```

Pushing the tag triggers [`.github/workflows/release.yml`](../.github/workflows/release.yml):
it validates the repository, builds the repo bundle, creates the release and
uploads `<tag>-repo.zip`, both checksums and both `SHA256SUMS` manifests.

### 3. Attach the full tag bundle and the source archives

The wheelhouse is stored in Git LFS (so CI only sees pointers) and the vendor
sources are not in git, so the workflow cannot attach them. From a machine that
has the materialised wheelhouse and the built artifacts:

```bash
export GITHUB_TOKEN=<token with contents:write>
python scripts/publish_release.py \
  --tag vllm-m1000-soc-patch-v0.1.1 \
  --sources-only \
  --extra dist/full/vllm-m1000-soc-patch-v0.1.1.zip \
  --extra dist/full/vllm-m1000-soc-patch-v0.1.1.zip.sha256
```

`publish_release.py` creates the release when missing, reuses it otherwise and
replaces assets with the same name. `--sources-only` uploads the three source
archives, `source_codes-SHA256SUMS` and `wheelhouse-SHA256SUMS`, plus every
`--extra` file.

### 4. Verify

```bash
gh release view vllm-m1000-soc-patch-v0.1.1 --repo Zmang-Tech/vllm-patch-sources
./scripts/fetch_sources.sh --verify-only
```

Check that the release has: the repo bundle + checksum, the full tag bundle +
checksum, `wheelhouse-SHA256SUMS`, `source_codes-SHA256SUMS` and the three
source archives. Also check that the wheelhouse is in LFS:
`git lfs ls-files | wc -l` (208) and `git lfs fsck`. Then run the manual source verification workflow (Actions →
*Verify sources and patches* → Run workflow, input
`vllm-m1000-soc-patch-v0.1.1`) — it downloads the source archives and checks all
nine patches against them.

Finally unpack the full tag bundle on a board and follow
[`INSTALL.md`](INSTALL.md) / [`MODELS.md`](MODELS.md).

## CI workflows

| Workflow | Purpose |
| --- | --- |
| [`ci.yml`](../.github/workflows/ci.yml) | Validation on every push/PR; builds the repo bundle as an artifact (the wheelhouse is not in git, so it is validated through its manifest) |
| [`release.yml`](../.github/workflows/release.yml) | Tag-driven release creation, repo bundle + checksum + manifests (`contents: write`) |
| [`verify-sources.yml`](../.github/workflows/verify-sources.yml) | Manual dispatch: downloads the release source archives, verifies their SHA-256 values and checks all nine patches |

Workflows use the automatically provided `GITHUB_TOKEN`; the tag-driven release
declares `contents: write`.

## Version bumps

1. Refresh `wheel/SHA256SUMS` and [`wheel/README.md`](../wheel/README.md) if the
   wheelhouse changed; refresh `source_codes/SHA256SUMS` and
   [`source_codes/README.md`](../source_codes/README.md) if the source snapshots
   changed.
2. Add a `CHANGELOG.md` entry and `docs/releases/v<version>.md` release notes.
3. Update the release-version references in `README.md`, `README.zh-CN.md`,
   `scripts/fetch_sources.sh`, `scripts/validate_repo.py` and this page.
4. Tag and push; do not move an existing release tag — publish a new patch
   version instead.

## Rollback

Delete the GitHub release and the tag (`gh release delete --cleanup-tag`), fix
the issue on the branch and publish a new patch version. Users pin the release
tag, so never rewrite an already published tag.
