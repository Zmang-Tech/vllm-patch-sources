# Building and rebuilding the wheels

The released wheelhouse
([`wheel/README.md`](../wheel/README.md)) is the canonical artifact set:
CPython 3.12 / MUSA 5.2.1 (MP22) on Linux `aarch64`. Rebuilding requires the
vendor MUSA toolchain on an `aarch64` host; it cannot run on GitHub-hosted
x86_64 runners. This page documents the vendor build entry points and how the
release artifacts were produced.

> `scripts/build_wheels.sh` automates the plain Python builds (MATE and
> vLLM-Omni). The vLLM / vLLM-MUSA / torch wheels are produced by the vendor
> MUSA build flow and collected from that environment.

## Build matrix

| Artifact | Source tree | Build entry point |
| --- | --- | --- |
| `mate-0.2.7-py3-none-any.whl` | `src/mate/` | `python -m build --wheel --no-isolation` (MATE README) |
| `mate_mubin-0.2.7-py3-none-any.whl` | `src/mate/mate-mubin/` | `python -m build --no-isolation --wheel` (pre-generated MATE kernels) |
| `vllm-0.28.1.dev0+g2cf0a6915.d20261210.empty-cp312-cp312-linux_aarch64.whl` | `src/vllm-musa-v028/third_party/vllm/` | vendor image flow (`vllm-musa` `docker/build_image.sh`, or editable install from the vllm-musa tree); the shipped wheel is the **`empty` target** build (no compiled extensions), version segment `.empty` |
| `vllm_musa-0.1.28-cp312-cp312-linux_aarch64.whl` | `src/vllm-musa-v028/` | `python -m build --wheel --no-isolation` after the vendored vLLM is in place (the MUSA `.so` files are built here; `patches/vllm_musa/0003` is required for the cp312 wheel metadata) |
| `vllm_omni-0.28.0+musa-py3-none-any.whl` | `src/vllm-omni-v028/` | `python -m build --wheel --no-isolation` with `SETUPTOOLS_SCM_PRETEND_VERSION=0.28.0+musa` |
| torch / torch_musa / triton_musa / wrappers | vendor wheels | produced by the Moore Threads `5.2.1+mp22` build line; the exact files are listed in [`wheel/SHA256SUMS`](../wheel/SHA256SUMS) |

## 1. Fetch and patch the sources

```bash
./scripts/fetch_sources.sh --extract ./src
./scripts/apply_patches.sh --src-dir ./src --check   # expect all nine already applied
```

All nine patches are pre-applied in the refreshed snapshots (the vLLM-MUSA
archive now also contains the CPython 3.12 build tree). The script verifies the
patched state, restores the inert worktree gitfiles and only changes files when
pointed at a pristine upstream tree.

## 2. Build MATE (and optional MUBIN kernels)

```bash
cd src/mate
python -m pip install --no-build-isolation --no-deps -e . -v   # editable check
python -m build --wheel --no-isolation                          # -> dist/mate-*.whl
cp dist/mate-*.whl ../../wheel/

cd mate-mubin
python -m build --no-isolation --wheel
cp dist/mate_mubin-*.whl ../../wheel/
```

MATE's build backend needs `torch`, `ninja`, `apache-tvm-ffi` and
`tilelang-musa==0.1.12` for its optional TileLang ops (see
`src/mate/pyproject.toml`). Install them from the wheelhouse / MUSA index first;
do not let pip replace PyTorch.

## 3. Build vLLM + vLLM-MUSA

The vendor flow is documented in `src/vllm-musa-v028/docs/installation.md` and
`src/vllm-musa-v028/docker/README.md`. On the board (or in the vendor image):

```bash
cd src/vllm-musa-v028
export MUSA_PIP_INDEX_URL=https://dl.mthreads.com/repo/api/pypi/pypi/simple
export PYPI_INDEX_URL=https://pypi.org/simple

# 1. MUSA/MT wheels from the vendor index, --no-deps, before anything public
pip install --no-deps --index-url "$MUSA_PIP_INDEX_URL" -r requirements/musa_private.txt
# 2. Public build/runtime deps
pip install --index-url "$PYPI_INDEX_URL" -r requirements/build.txt -r requirements/common.txt
# 3. Vendored + patched vLLM is installed editable by the vllm-musa build
pip install -e . --no-build-isolation -v
```

The `vllm-musa` `setup.py` clones/patches `third_party/vllm`, builds the MUSA
extensions and installs the vendored vLLM editable. To collect wheels:

* `vllm_musa`: `python -m build --wheel --no-isolation` in `src/vllm-musa-v028`
  (the MUSA extensions are built by `setup.py`).
* `vllm`: build from `src/vllm-musa-v028/third_party/vllm` in the same
  environment (the shipped wheel is the `empty` target build, i.e. Python code
  only, with the MUSA kernels provided by `vllm_musa`). The vendor Dockerfile
  (`src/vllm-musa-v028/docker/musa.Dockerfile`) is the reference environment.

Keep the vendor's `--no-deps` discipline: a single unpinned resolve can replace
`torch_musa` with a CUDA build and break the whole stack. The MUSA kernel builds
in this release used the clang shim in [`musa_sdk/`](../musa_sdk/README.md).

## 4. Build vLLM-Omni

```bash
cd src/vllm-omni-v028
# the snapshot already contains all vllm_omni patches; --check just reports
../scripts/apply_patches.sh --src-dir .. --check
SETUPTOOLS_SCM_PRETEND_VERSION=0.28.0+musa \
  python -m build --wheel --no-isolation
cp dist/vllm_omni-*.whl ../../wheel/
```

The package is pure Python (`py3-none-any`); the build must run in the same
environment that provides `vllm` because its metadata is derived from the
vendored vLLM version.

## 5. Refresh the wheelhouse manifest and package the release

```bash
# regenerate the tracked manifest (paths relative to wheel/)
cd wheel
find . -type f ! -name README.md ! -name SHA256SUMS -print0 \
  | sort -z | xargs -0 sha256sum > SHA256SUMS
cd ..

python scripts/validate_repo.py
python scripts/package_release.py --version 0.1.0 --outdir dist         # repo bundle
python scripts/package_tag_bundle.py --version 0.1.0 --outdir dist/full # full tag bundle
```

The full tag bundle (`dist/full/vllm-m1000-soc-patch-v0.1.1.zip`, ~866 MiB)
contains the repository plus the complete wheelhouse and is the artifact boards
unpack for offline installation. Then run the acceptance procedure in
[`MODELS.md`](MODELS.md) on the board before publishing.

## Why the wheel builds are not in CI

* GitHub-hosted runners are x86_64 and have no MUSA driver/toolkit, so MUSA
  kernels cannot be compiled or exercised.
* The wheelhouse is ~865 MiB and is distributed as a release asset; CI validates
  its manifest and the key wheel metadata instead.
* Runtime validation requires real MP22 hardware.

If a self-hosted MUSA runner is added later, extend `ci.yml` with a job that
reuses the steps above; the validation job is hardware-independent by design.
