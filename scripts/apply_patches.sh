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
#   src/vllm-musa-v028/                        vLLM-MUSA plug-in repository root
#   src/vllm-omni-v028/                        vLLM-Omni repository root
#
# The bundled snapshots already contain the older patches; the Python 3.12 /
# optional-TileLang patch set is applied by this script. It is idempotent: a
# patch that is already applied (detected with `git apply --reverse --check`) is
# skipped. If you point it at a git checkout of vLLM-Omni instead, it first
# switches the tree to tag v0.28.0, because the vllm_omni patches were generated
# against that release.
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
  --no-checkout    Never switch a git vLLM-Omni checkout to ${OMNI_REF}
  --omni-ref REF   Revision used when the vLLM-Omni tree is a git checkout
                   (default ${OMNI_REF}; bundled snapshots are already patched)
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
    [vllm_musa]="vllm-musa-v028"
    [vllm_omni]="vllm-omni-v028"
)
declare -A GROUP_NOTES=(
    [mate]="MATE repo root (patched snapshot)"
    [vllm]="vendored vLLM repo root (patched snapshot)"
    [vllm_musa]="vLLM-MUSA plug-in repo root (new Python 3.12 / optional-TileLang patches)"
    [vllm_omni]="vLLM-Omni v0.28.0 snapshot (patches 0001-0003 pre-applied)"
)
GROUP_ORDER=(mate vllm vllm_musa vllm_omni)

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

# The sources are commonly extracted into ./src inside this git repository.
# Without a ceiling, git discovers the outer (SHA-256) repository from the
# extracted tree and `git apply --check` then reports "Skipped patch" instead of
# evaluating the patch. Stop repository discovery at --src-dir so the vendor
# trees behave exactly like standalone checkouts.
export GIT_CEILING_DIRECTORIES="${SRC_DIR}${GIT_CEILING_DIRECTORIES:+:${GIT_CEILING_DIRECTORIES}}"

GIT_APPLY=(git -c core.autocrlf=false apply -p1)
# Force LF semantics for every git call so the patches keep applying even on a
# Windows checkout where the global core.autocrlf is enabled.
GIT=(git -c core.autocrlf=false)

# Set by prepare_omni_ref() in --check mode: a temporary export of the
# requested vLLM-Omni revision that is used instead of the current worktree.
OMNI_CHECK_DIR=""
# Extracted vendor snapshots may ship a git *worktree* metadata file (.git is a
# file pointing at a build-machine path). Git then refuses to run in the tree
# ("gitfile does not point to a valid repository"), which also breaks
# `git apply`. Such inert gitfiles are moved aside for the duration of the run
# and restored by the EXIT trap.
DISABLED_GITFILES=()
cleanup() {
    local dir
    for dir in "${DISABLED_GITFILES[@]:-}"; do
        if [[ -f "$dir/.git.disabled-by-apply-patches" && ! -e "$dir/.git" ]]; then
            mv "$dir/.git.disabled-by-apply-patches" "$dir/.git"
        fi
    done
    if [[ -n "$OMNI_CHECK_DIR" && -d "$OMNI_CHECK_DIR" ]]; then
        rm -rf "$OMNI_CHECK_DIR"
    fi
}
trap cleanup EXIT

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
neutralize_inert_gitfile() {
    local dir="$1"
    local target=""
    if [[ ! -e "$dir/.git" && -f "$dir/.git.disabled-by-apply-patches" ]]; then
        # Interrupted previous run: remember the directory so cleanup restores it.
        DISABLED_GITFILES+=("$dir")
        return 0
    fi
    [[ -f "$dir/.git" ]] || return 0
    target="$(sed -n 's/^gitdir: *//p' "$dir/.git" | head -n 1)"
    if [[ -n "$target" && "$target" != /* && "$target" != [A-Za-z]:* ]]; then
        target="$dir/$target"
    fi
    if [[ -n "$target" && -d "$target" ]]; then
        return 0
    fi
    mv "$dir/.git" "$dir/.git.disabled-by-apply-patches"
    DISABLED_GITFILES+=("$dir")
    echo "[info] ignoring inert git worktree file $dir/.git (gitdir: ${target:-unknown})"
}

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

    # Both vendor snapshots that are shipped as git worktrees contain an inert
    # .git gitfile pointing at the build machine; neutralize it so git apply runs.
    neutralize_inert_gitfile "$dir"

    if [[ "$group" == "vllm_omni" ]]; then
        if [[ $NO_CHECKOUT -eq 0 ]]; then
            prepare_omni_ref "$dir" "$OMNI_REF" || return 1
        fi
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
