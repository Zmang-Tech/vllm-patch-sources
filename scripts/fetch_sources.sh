#!/usr/bin/env bash
# Download and verify the large source snapshots attached to a GitHub release,
# and optionally extract them next to the working directory.
#
# Usage:
#   ./scripts/fetch_sources.sh                       # download + verify
#   ./scripts/fetch_sources.sh --verify-only         # verify existing archives
#   ./scripts/fetch_sources.sh --extract ./src       # download + extract
#   ./scripts/fetch_sources.sh --tag vllm-m1000-soc-patch-v0.0.2
#
# The archives are not committed to git (each is >100 MiB); they are attached
# to the release tag. Checksums come from source_codes/SHA256SUMS.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="${REPO:-Zmang-Tech/vllm-patch-sources}"
TAG="${RELEASE_TAG:-vllm-m1000-soc-patch-v0.0.2}"
DEST_DIR="${REPO_ROOT}/source_codes"
EXTRACT_DIR=""
VERIFY_ONLY=0
CHECKSUM_FILE="${DEST_DIR}/SHA256SUMS"

usage() {
    sed -n '2,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    cat <<'EOF'

Options:
  --tag TAG         Release tag (default: $RELEASE_TAG or vllm-m1000-soc-patch-v0.0.2)
  --dest-dir DIR    Where archives are stored (default: <repo>/source_codes)
  --extract DIR     Extract the archives into DIR after verification
  --verify-only     Do not download; only verify the archives already present
  --repo OWNER/NAME GitHub repository (default: Zmang-Tech/vllm-patch-sources)
  -h, --help        Show this help
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --tag) TAG="$2"; shift 2 ;;
        --dest-dir) DEST_DIR="$2"; CHECKSUM_FILE="$DEST_DIR/SHA256SUMS"; shift 2 ;;
        --extract) EXTRACT_DIR="$2"; shift 2 ;;
        --verify-only) VERIFY_ONLY=1; shift ;;
        --repo) REPO="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
done

mkdir -p "$DEST_DIR"

sha256_of() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | awk '{print $1}'
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}'
    else
        echo "error: sha256sum or shasum is required" >&2
        exit 2
    fi
}

# Parse <hash>  <name> from SHA256SUMS (ignore comments/blank lines).
checksums() {
    awk 'NF >= 2 && $1 !~ /^#/ { name=$0; sub(/^[^ ]+[ ]+[ *]?/, "", name); print $1, name }' "$CHECKSUM_FILE"
}

if [[ ! -f "$CHECKSUM_FILE" ]]; then
    echo "error: checksum file not found: $CHECKSUM_FILE" >&2
    exit 2
fi

download() {
    local name="$1" expected="$2"
    local target="$DEST_DIR/$name"
    if [[ -f "$target" ]]; then
        local actual
        actual="$(sha256_of "$target")"
        if [[ "$actual" == "$expected" ]]; then
            echo "[skip] $name (already present, sha256 matches)"
            return 0
        fi
        echo "[warn] $name exists but the checksum differs; re-downloading"
        rm -f "$target"
    fi
    local url="https://github.com/${REPO}/releases/download/${TAG}/${name}"
    local auth=()
    if [[ -n "${GITHUB_TOKEN:-}" ]]; then
        auth=(-H "Authorization: token ${GITHUB_TOKEN}")
    fi
    echo "[get]  $name <- $url"
    if ! curl -fL --retry 3 --retry-delay 2 -o "${target}.part" "${auth[@]}" "$url"; then
        rm -f "${target}.part"
        echo "error: download failed for $url" >&2
        echo "       (is the release tag correct, and are you authenticated if the repo is private?)" >&2
        exit 1
    fi
    local actual
    actual="$(sha256_of "${target}.part")"
    if [[ "$actual" != "$expected" ]]; then
        rm -f "${target}.part"
        echo "error: checksum mismatch for $name" >&2
        echo "       expected: $expected" >&2
        echo "       actual:   $actual" >&2
        exit 1
    fi
    mv "${target}.part" "$target"
    echo "[ok]   $name ($(du -h "$target" | cut -f1))"
}

verify_only() {
    local failures=0
    while read -r expected name; do
        local target="$DEST_DIR/$name"
        if [[ ! -f "$target" ]]; then
            echo "[fail] $name missing"
            failures=$((failures + 1))
            continue
        fi
        local actual
        actual="$(sha256_of "$target")"
        if [[ "$actual" == "$expected" ]]; then
            echo "[ok]   $name"
        else
            echo "[fail] $name checksum mismatch"
            failures=$((failures + 1))
        fi
    done < <(checksums)
    if [[ $failures -gt 0 ]]; then
        echo "RESULT: FAILED ($failures archive(s))"
        exit 1
    fi
    echo "RESULT: OK (all source archives verified)"
}

if [[ $VERIFY_ONLY -eq 1 ]]; then
    verify_only
else
    while read -r expected name; do
        download "$name" "$expected"
    done < <(checksums)
    verify_only
fi

if [[ -n "$EXTRACT_DIR" ]]; then
    mkdir -p "$EXTRACT_DIR"
    echo
    while read -r _expected name; do
        case "$name" in
            *.tar.gz|*.tgz)
                echo "[extract] $name -> $EXTRACT_DIR"
                tar -xzf "$DEST_DIR/$name" -C "$EXTRACT_DIR"
                ;;
            *.zip)
                echo "[extract] $name -> $EXTRACT_DIR"
                ( cd "$EXTRACT_DIR" && unzip -q -o "$DEST_DIR/$name" )
                ;;
        esac
    done < <(checksums)
    echo "Sources extracted to: $EXTRACT_DIR"
    echo "Next: ./scripts/apply_patches.sh --src-dir \"$EXTRACT_DIR\" --check"
fi
