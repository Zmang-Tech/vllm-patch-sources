# Building and rebuilding the wheels

The wheels committed in [`wheel/`](../wheel/README.md) are the canonical
artifacts. Rebuilding them requires the vendor MUSA toolchain (MUSA SDK 5.2.0,
`torch_musa` 2.11.0.post2) on Linux `aarch64` with CPython 3.10; the build cannot
be cross-compiled from x86_64 and cannot run on GitHub-hosted runners. This page
documents the vendor build entry points and what the shipped artifacts are.

> `scripts/build_wheels.sh` automates the steps that are plain Python builds
> (MATE and vLLM-Omni). The vLLM / vLLM-MUSA wheels are produced by the vendor
> image flow and are copied out of that build environment.

## Build matrix

| Artifact | Source tree | Build entry point |
| --- | --- | --- |
| `mate-0.2.7-py3-none-any.whl` | `src/mate/` | `python -m build --wheel --no-isolation` (MATE README) |
| `vllm-0.28.1.dev0+g2cf0a6915….whl` | `src/vllm-musa-v028/third_party/vllm/` | vendor image flow (`vllm-musa` `docker/build_image.sh`, or editable install from the vllm-musa tree); the shipped wheel is the **`empty` target** build (no compiled extensions), version segment `.empty` |
| `vllm_musa-0.1.28-cp310-cp310-linux_aarch64.whl` | `src/vllm-musa-v028/` | `python -m pip install -e . --no-build-isolation -v` / `python -m build` after the vendored vLLM is in place (the MUSA `.so` files are built here) |
| `vllm_omni-0.28.0+musa-py3-none-any.whl` | `src/vllm-omni-v028/` (pre-patched `v0.28.0` snapshot) | `python -m build --wheel --no-isolation` (pure Python; set `SETUPTOOLS_SCM_PRETEND_VERSION=0.28.0+musa` to reproduce the exact local version) |

## 1. Fetch and patch the sources

```bash
./scripts/fetch_sources.sh --extract ./src
./scripts/apply_patches.sh --src-dir ./src
```

`apply_patches.sh` verifies the bundled snapshots and reports all five patches
as already applied (the vLLM-Omni snapshot ships pre-patched). Point it at a
pristine upstream tree if you ever need to re-apply the patches from scratch.

## 2. Build MATE

```bash
cd src/mate
python -m pip install --no-build-isolation --no-deps -e . -v   # editable check
python -m build --wheel --no-isolation                          # -> dist/mate-*.whl
cp dist/mate-*.whl ../../wheel/
```

MATE's build backend needs `torch`, `ninja`, `apache-tvm-ffi` and
`tilelang-musa==0.1.12` for its optional TileLang ops (see
`src/mate/pyproject.toml`). Install them from the MUSA index before building;
do not let pip reinstall PyTorch.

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
`torch_musa` with a CUDA build and break the whole stack.

## 4. Build vLLM-Omni

```bash
cd src/vllm-omni-v028
# the snapshot already contains patches 0001-0003; verify with:
../scripts/apply_patches.sh --src-dir .. --check
SETUPTOOLS_SCM_PRETEND_VERSION=0.28.0+musa \
  python -m build --wheel --no-isolation
cp dist/vllm_omni-*.whl ../../wheel/
```

The package is pure Python (`py3-none-any`); the build must run in the same
environment that provides `vllm` because its metadata is derived from the
vendored vLLM version. The bundled snapshot ships `vllm_omni/_version.py` with
`0.28.0+musa`, so forcing the version keeps the rebuild reproducible.

## 5. Refresh checksums and validate

```bash
cd wheel && sha256sum *.whl > SHA256SUMS && cd ..
./scripts/validate_repo.py
```

Then update the artifact table in [`wheel/README.md`](../wheel/README.md) and
run the acceptance procedure in [`MODELS.md`](MODELS.md) on the board before
publishing a release.

## Why the build is not in CI

* GitHub-hosted runners are x86_64 and have no MUSA driver/toolkit, so MUSA
  kernels cannot be compiled or exercised.
* The source snapshots are hundreds of MiB; building them on every PR would be
  wasteful. CI validates repository integrity, artifact metadata and patches
  instead (see [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)).
* Runtime validation requires real MP22 hardware.

If a self-hosted MUSA runner is added later, extend `ci.yml` with a job that
reuses the steps above; the workflow is deliberately structured so that the
validation job stays hardware-independent.
