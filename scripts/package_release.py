#!/usr/bin/env python3
"""Build the release bundle ``vllm-m1000-soc-patch-<version>.zip``.

The bundle is a self-contained snapshot of the repository *without* the large
source archives (those are release assets): wheels, patches, model configs,
docs, scripts and assets. It also embeds ``RELEASE_INFO.json`` with the release
identity and per-file SHA-256 values.

The archive is deterministic: entries are sorted, timestamps are fixed and the
compression level is pinned, so the same inputs produce the same SHA-256.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAG_PREFIX = "vllm-m1000-soc-patch-v"
FIXED_DATE = (1980, 1, 1, 0, 0, 0)
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".log", ".tmp", ".DS_Store"}
EXCLUDED_PARTS = {"__pycache__", ".git", ".tmp-inspect", ".release-staging", "dist"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_commit(root: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True,
        )
        return result.stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def collect_files(root: Path) -> list[Path]:
    selected: list[Path] = []

    def add(path: Path) -> None:
        if not path.is_file():
            return
        if any(part in EXCLUDED_PARTS for part in path.relative_to(root).parts):
            return
        if path.suffix in EXCLUDED_SUFFIXES or path.name == ".DS_Store":
            return
        selected.append(path)

    for name in ["README.md", "README.zh-CN.md", "LICENSE", "CHANGELOG.md"]:
        add(root / name)
    for directory in ["docs", "patches", "models", "assets", "scripts", ".github"]:
        for path in sorted((root / directory).rglob("*")):
            add(path)
    for path in sorted((root / "wheel").glob("*.whl")):
        add(path)
    for name in ["wheel/SHA256SUMS", "wheel/README.md",
                 "source_codes/SHA256SUMS", "source_codes/README.md"]:
        add(root / name)
    # Drop anything under docs/releases? No: release notes are part of the docs.
    unique = {}
    for path in selected:
        unique[path.relative_to(root).as_posix()] = path
    return [unique[key] for key in sorted(unique)]


def build_bundle(root: Path, tag: str, outdir: Path) -> tuple[Path, str]:
    files = collect_files(root)
    wheels = [p for p in files if p.suffix == ".whl"]
    if len(wheels) != 4:
        print(f"WARN: expected 4 wheels, found {len(wheels)}", file=sys.stderr)

    manifest_files = []
    for path in files:
        manifest_files.append({
            "path": path.relative_to(root).as_posix(),
            "size": path.stat().st_size,
            "sha256": sha256(path),
        })
    version = tag[len(TAG_PREFIX):]
    release_info = {
        "name": "vllm-patch-sources",
        "release": tag,
        "version": version,
        "platform": "MUSA aarch64 / CPython 3.10 (M1000 MQ50)",
        "commit": git_commit(root),
        "files": manifest_files,
    }
    manifest_bytes = (json.dumps(release_info, indent=2, sort_keys=True) + "\n").encode("utf-8")

    outdir.mkdir(parents=True, exist_ok=True)
    bundle = outdir / f"{tag}.zip"
    tmp_bundle = bundle.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp_bundle, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            arcname = path.relative_to(root).as_posix()
            info = zipfile.ZipInfo(arcname, date_time=FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes(), compresslevel=9)
        info = zipfile.ZipInfo("RELEASE_INFO.json", date_time=FIXED_DATE)
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        archive.writestr(info, manifest_bytes, compresslevel=9)
    tmp_bundle.replace(bundle)

    checksum = sha256(bundle)
    checksum_file = outdir / f"{tag}.zip.sha256"
    checksum_file.write_text(f"{checksum}  {bundle.name}\n", encoding="utf-8")

    print(f"bundle:   {bundle} ({bundle.stat().st_size} bytes)")
    print(f"sha256:   {checksum}")
    print(f"checksum: {checksum_file}")
    print(f"files:    {len(files)} + RELEASE_INFO.json")
    print(f"wheels:   {', '.join(p.name for p in wheels)}")
    return bundle, checksum


def normalize_tag(version: str | None, tag: str | None) -> str:
    if tag:
        if not tag.startswith(TAG_PREFIX):
            raise SystemExit(f"error: tag must start with {TAG_PREFIX!r}: {tag}")
        return tag
    if not version:
        raise SystemExit("error: provide --version (e.g. 0.0.1) or --tag")
    version = version[1:] if version.startswith("v") else version
    if version.startswith(TAG_PREFIX[1:]):
        version = version[len(TAG_PREFIX) - 1:]
    if not VERSION_RE.match(version):
        raise SystemExit(f"error: invalid version {version!r}")
    return f"{TAG_PREFIX}{version}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", help="release version, e.g. 0.0.2")
    parser.add_argument("--tag", help="full release tag, e.g. vllm-m1000-soc-patch-v0.0.2")
    parser.add_argument("--outdir", default=str(ROOT / "dist"), help="output directory (default: <repo>/dist)")
    parser.add_argument("--root", default=str(ROOT), help="repository root (default: this checkout)")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    tag = normalize_tag(args.version, args.tag)
    build_bundle(root, tag, Path(args.outdir).resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
