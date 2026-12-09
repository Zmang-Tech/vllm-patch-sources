#!/usr/bin/env bash
# Apply (or check) the board patches against extracted vendor sources.
#
# Usage:
#   ./scripts/apply_patches.sh --src-dir ./src --check
#   ./scripts/apply_patches.sh --src-dir ./src
#   ./scripts/apply_patches.sh --src-dir ./src --list
#
# Source layout expected under --src-dir (see scripts/fetch_sources.sh):
#   src/mate/                                  MATE repository root
#   src/vllm-musa-v028/third_party/vllm/       vLLM repository root
#   src/vllm-omni/                             vLLM-Omni repository root
#
# The script is idempotent: a patch that is already applied (detected with
# `git apply --reverse --check`) is skipped. When the vLLM-Omni tree is a git
# repository it is checked out at tag v0.28.0 first, because the vllm_omni
# patches were generated against that release.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR=""
CHECK_ONLY=0
LIST_ONLY=0
NO_CHECKOUT=0
OMNI_REF="v0.28.0"

usage() {
    sed -n '2,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    cat <<'EOF'

Options:
  --src-dir DIR    Directory containing the extracted sources (required)
  --check          Only report what would happen; never modify the sources
  --list           Print the patch inventory and exit
  --no-checkout    Do not check out vLLM-Omni ${OMNI_REF} automatically
  --omni-ref REF   Revision to check out of the vLLM-Omni clone (default v0.28.0)
  -h, --help       Show this help
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --src-dir) SRC_DIR="$2"; shift 2 ;;
        --check) CHECK_ONLY=1; shift ;;
        --list) LIST_ONLY=1; shift ;;
        --no-checkout) NO_CHECKOUT=1; shift ;;
        --omni-ref) OMNI_REF="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
done

if [[ -z "$SRC_DIR" && $LIST_ONLY -eq 0 ]]; then
    echo "error: --src-dir is required (or use --list)" >&2
    usage >&2
    exit 2
fi

# ---------------------------------------------------------------------------
# Patch inventory
# ---------------------------------------------------------------------------
declare -A GROUP_DIRS=(
    [mate]="mate"
    [vllm]="vllm-musa-v028/third_party/vllm"
    [vllm_omni]="vllm-omni"
)
declare -A GROUP_NOTES=(
    [mate]="MATE repo root (patched snapshot)"
    [vllm]="vendored vLLM repo root (patched snapshot)"
    [vllm_omni]="vLLM-Omni repo root (needs a ${OMNI_REF} worktree)"
)
GROUP_ORDER=(mate vllm vllm_omni)

if [[ $LIST_ONLY -eq 1 ]]; then
    printf '%-12s %-58s %s\n' "GROUP" "PATCH" "BASE"
    for group in "${GROUP_ORDER[@]}"; do
        for patch in "$REPO_ROOT/patches/$group"/*.patch; do
            [[ -e "$patch" ]] || continue
            printf '%-12s %-58s %s\n' "$group" "$(basename "$patch")" "${GROUP_NOTES[$group]}"
        done
    done
    exit 0
fi

if [[ ! -d "$SRC_DIR" ]]; then
    echo "error: source directory not found: $SRC_DIR" >&2
    echo "       run ./scripts/fetch_sources.sh --extract \"$SRC_DIR\" first" >&2
    exit 2
fi
SRC_DIR="$(cd "$SRC_DIR" && pwd)"

if ! command -v git >/dev/null 2>&1; then
    echo "error: git is required to apply patches" >&2
    exit 2
fi

GIT_APPLY=(git -c core.autocrlf=false apply -p1)
# Force LF semantics for every git call so the patches keep applying even on a
# Windows checkout where the global core.autocrlf is enabled.
GIT=(git -c core.autocrlf=false)

# Set by prepare_omni_ref() in --check mode: a temporary export of the
# requested vLLM-Omni revision that is used instead of the current worktree.
OMNI_CHECK_DIR=""
cleanup() {
    if [[ -n "$OMNI_CHECK_DIR" && -d "$OMNI_CHECK_DIR" ]]; then
        rm -rf "$OMNI_CHECK_DIR"
    fi
}
trap cleanup EXIT

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
prepare_omni_ref() {
    local dir="$1"
    local ref="$2"
    if [[ ! -d "$dir/.git" ]]; then
        echo "[info] $dir is not a git repository; using the working tree as-is"
        return 0
    fi
    if ! "${GIT[@]}" -C "$dir" rev-parse --verify --quiet "${ref}^{commit}" >/dev/null; then
        echo "[warn] tag/ref '$ref' is not present in $dir; using the working tree as-is"
        return 0
    fi
    local want current
    want="$("${GIT[@]}" -C "$dir" rev-parse "${ref}^{commit}")"
    current="$("${GIT[@]}" -C "$dir" rev-parse HEAD 2>/dev/null || true)"

    # --check must never touch the extracted tree. If the worktree is already at
    # the requested revision, report the state of the actual worktree (so that a
    # previously patched tree shows up as "already applied"); otherwise verify
    # the patches against a temporary export of the revision.
    if [[ $CHECK_ONLY -eq 1 ]]; then
        if [[ "$current" == "$want" ]]; then
            echo "[info] vLLM-Omni is checked out at $ref ($want); checking the worktree"
        else
            omni_export_check "$dir" "$ref" "$want"
        fi
        return 0
    fi

    if [[ "$current" == "$want" ]]; then
        echo "[info] vLLM-Omni already checked out at $ref ($want)"
        return 0
    fi
    local dirty
    dirty="$("${GIT[@]}" -c core.fileMode=false -C "$dir" status --porcelain --untracked-files=no | wc -l | tr -d ' ')"
    if [[ "$dirty" != "0" ]]; then
        echo "[warn] vLLM-Omni worktree has $dirty locally modified file(s); they are discarded by the checkout of $ref" >&2
    fi
    echo "[info] checking out vLLM-Omni $ref ($want)"
    "${GIT[@]}" -C "$dir" checkout --force --quiet "$ref"
    return 0
}

# In --check mode, export the requested revision into a temporary directory and
# verify the patches against that export (never touching the extracted tree).
omni_export_check() {
    local dir="$1" ref="$2" want="$3"
    local tmp
    tmp="$(mktemp -d 2>/dev/null || mktemp -d -t vllm-omni-check)"
    if "${GIT[@]}" -C "$dir" archive --format=tar "$ref" | tar -x -C "$tmp"; then
        ( cd "$tmp" && git init -q )
        OMNI_CHECK_DIR="$tmp"
        echo "[info] checking patches against a temporary export of vLLM-Omni $ref ($want)"
    else
        rm -rf "$tmp"
        echo "[warn] could not export vLLM-Omni $ref; checking the current worktree instead" >&2
    fi
}

apply_group() {
    local group="$1"
    local rel="${GROUP_DIRS[$group]}"
    local dir="$SRC_DIR/$rel"
    local failures=0

    echo
    echo "== $group -> $rel"
    if [[ ! -d "$dir" ]]; then
        echo "  [fail] source directory missing: $dir"
        echo "         (extract the release archives with scripts/fetch_sources.sh --extract)"
        return 1
    fi

    if [[ "$group" == "vllm_omni" && $NO_CHECKOUT -eq 0 ]]; then
        prepare_omni_ref "$dir" "$OMNI_REF" || return 1
        if [[ -n "$OMNI_CHECK_DIR" ]]; then
            dir="$OMNI_CHECK_DIR"
        fi
    fi

    local patches=()
    local patch
    for patch in "$REPO_ROOT/patches/$group"/*.patch; do
        [[ -e "$patch" ]] || continue
        patches+=("$patch")
    done
    if [[ ${#patches[@]} -eq 0 ]]; then
        echo "  [warn] no patches found for $group"
        return 0
    fi

    for patch in "${patches[@]}"; do
        local name
        name="$(basename "$patch")"
        if ( cd "$dir" && "${GIT_APPLY[@]}" --reverse --check "$patch" >/dev/null 2>&1 ); then
            echo "  [skip] $name (already applied)"
            continue
        fi
        if ( cd "$dir" && "${GIT_APPLY[@]}" --check "$patch" >/dev/null 2>&1 ); then
            if [[ $CHECK_ONLY -eq 1 ]]; then
                echo "  [ok]   $name (applies cleanly)"
            else
                ( cd "$dir" && "${GIT_APPLY[@]}" "$patch" )
                echo "  [done] $name"
            fi
            continue
        fi
        echo "  [fail] $name (does not apply and is not already applied)"
        echo "         cwd: $dir"
        echo "         base: ${GROUP_NOTES[$group]}"
        failures=$((failures + 1))
    done

    if [[ $failures -gt 0 ]]; then
        return 1
    fi
    return 0
}

overall=0
for group in "${GROUP_ORDER[@]}"; do
    apply_group "$group" || overall=1
done

echo
if [[ $overall -ne 0 ]]; then
    echo "RESULT: FAILED  (one or more patches could not be applied)"
    exit 1
fi
if [[ $CHECK_ONLY -eq 1 ]]; then
    echo "RESULT: OK (all patches apply to, or are already present in, the sources)"
else
    echo "RESULT: OK (sources are patched)"
fi
