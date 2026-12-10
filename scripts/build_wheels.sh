#!/usr/bin/env bash
# Build the wheels that are plain Python builds from the extracted sources.
#
# The canonical artifact set is the offline wheelhouse distributed with the
# release tag bundle; rebuilding the MUSA wheels requires the vendor toolchain on
# Linux aarch64 / CPython 3.12 (MUSA SDK 5.2.1 MP22, torch_musa 2.11.0.post1).
# See docs/BUILD.md for the complete matrix.
#
# Usage:
#   ./scripts/build_wheels.sh --src-dir ./src --component mate
#   ./scripts/build_wheels.sh --src-dir ./src --component vllm-omni --out-dir ./wheel
#   ./scripts/build_wheels.sh --src-dir ./src --component all
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR=""
OUT_DIR="$REPO_ROOT/wheel"
COMPONENT="all"

usage() {
    sed -n '2,14p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    cat <<'EOF'

Options:
  --src-dir DIR     Directory with extracted sources (see scripts/fetch_sources.sh)
  --out-dir DIR     Output directory for wheels (default: <repo>/wheel)
  --component NAME  mate | vllm-omni | all (default: all)
  -h, --help        Show this help

The vLLM and vLLM-MUSA wheels are produced by the vendor image flow
(vllm-musa docker/build_image.sh or an editable install on the board). This
script prints the exact steps instead of guessing a cross-build recipe.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --src-dir) SRC_DIR="$2"; shift 2 ;;
        --out-dir) OUT_DIR="$2"; shift 2 ;;
        --component) COMPONENT="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
done

if [[ -z "$SRC_DIR" ]]; then
    echo "error: --src-dir is required" >&2
    usage >&2
    exit 2
fi
if [[ ! -d "$SRC_DIR" ]]; then
    echo "error: source directory not found: $SRC_DIR" >&2
    echo "       run ./scripts/fetch_sources.sh --extract \"$SRC_DIR\" first" >&2
    exit 2
fi
SRC_DIR="$(cd "$SRC_DIR" && pwd)"
mkdir -p "$OUT_DIR"

if ! python -c "import build" >/dev/null 2>&1; then
    echo "error: the 'build' package is required: python -m pip install build" >&2
    exit 2
fi

# Apply the board patches first; the script is idempotent.
"${REPO_ROOT}/scripts/apply_patches.sh" --src-dir "$SRC_DIR" --check

build_mate() {
    local src="$SRC_DIR/mate"
    echo
    echo "== building MATE from $src"
    if [[ ! -d "$src" ]]; then
        echo "error: missing $src" >&2
        return 1
    fi
    python -m build --wheel --no-isolation --outdir "$OUT_DIR" --project-dir "$src"
}

build_vllm_omni() {
    local src="$SRC_DIR/vllm-omni-v028"
    echo
    echo "== building vLLM-Omni from $src"
    if [[ ! -d "$src" ]]; then
        echo "error: missing $src" >&2
        return 1
    fi
    # The bundled snapshot is vLLM-Omni v0.28.0 with the board patches applied;
    # the shipped wheel is versioned 0.28.0+musa to match the stack.
    SETUPTOOLS_SCM_PRETEND_VERSION="${VLLM_OMNI_WHEEL_VERSION:-0.28.0+musa}" \
        python -m build --wheel --no-isolation --outdir "$OUT_DIR" --project-dir "$src"
}

print_vendor_guidance() {
    echo
    echo "== vLLM / vLLM-MUSA wheels"
    echo "These are produced by the vendor MUSA build flow (see docs/BUILD.md):"
    echo "  1. cd \"$SRC_DIR/vllm-musa-v028\""
    echo "  2. install requirements/musa_private.txt from the Moore Threads index (--no-deps)"
    echo "  3. pip install -e . --no-build-isolation -v   # builds vendored vLLM + the plugin"
    echo "  4. collect vllm + vllm_musa wheels from the build environment"
    echo "Alternatively build the vendor image: bash \"$SRC_DIR/vllm-musa-v028/docker/build_image.sh\""
}

case "$COMPONENT" in
    mate) build_mate ;;
    vllm-omni|vllm_omni) build_vllm_omni ;;
    all)
        build_mate
        build_vllm_omni
        print_vendor_guidance
        ;;
    *) echo "error: unknown component '$COMPONENT' (mate|vllm-omni|all)" >&2; exit 2 ;;
esac

if command -v sha256sum >/dev/null 2>&1; then
    ( cd "$OUT_DIR" && sha256sum ./*.whl > SHA256SUMS )
    echo
    echo "Refreshed $OUT_DIR/SHA256SUMS"
fi
echo "Done. Validate with: python scripts/validate_repo.py"
