#!/usr/bin/env python3
"""Build the full tag bundle ``<tag>.zip`` including the offline wheelhouse.

This is the artifact a board can consume without network access: repository
sources/docs/patches plus the complete Python 3.12 / MUSA 5.2.1 wheelhouse
(``wheel/*.whl`` + ``wheel/libs/``) and its manifest. It is uploaded as a
release asset; it is far too large (and contains files above GitHub's 100 MiB
git limit) to be committed to git.

Layout inside the archive::

    README.md, docs/, patches/, models/, scripts/, .github/, musa_sdk/
    constraints312.txt, requirements312.txt, source_codes/...
    wheel/SHA256SUMS, wheel/README.md, wheel/*.whl, wheel/libs/*
    RELEASE_INFO.json

Usage::

    python scripts/package_tag_bundle.py --tag vllm-m1000-soc-patch-v0.1.1
    python scripts/package_tag_bundle.py --version 0.1.0 --outdir dist/full
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAG_PREFIX = "vllm-m1000-soc-patch-v"
FIXED_DATE = (1980, 1, 1, 0, 0, 0)
CHUNK = 1024 * 1024
EXCLUDED_PARTS = {"__pycache__", ".git", ".tmp-inspect", ".release-staging", "dist", ".new-src"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".log", ".tmp"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK), b""):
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


def repo_files(root: Path) -> list[Path]:
    """Repository text files (the same selection as package_release.py)."""
    selected: list[Path] = []

    def add(path: Path) -> None:
        if not path.is_file():
            return
        if any(part in EXCLUDED_PARTS for part in path.relative_to(root).parts):
            return
        if path.suffix in EXCLUDED_SUFFIXES:
            return
        selected.append(path)

    for name in ["README.md", "README.zh-CN.md", "LICENSE", "CHANGELOG.md",
                 "constraints312.txt", "requirements312.txt"]:
        add(root / name)
    for directory in ["docs", "patches", "models", "assets", "scripts", ".github", "musa_sdk"]:
        for path in sorted((root / directory).rglob("*")):
            add(path)
    for name in ["wheel/SHA256SUMS", "wheel/README.md",
                 "source_codes/SHA256SUMS", "source_codes/README.md"]:
        add(root / name)
    # Never package binary wheels into the repository part of the bundle.
    selected = [p for p in selected if p.suffix != ".whl" and not p.relative_to(root).as_posix().startswith("wheel/libs/")]
    unique = {}
    for path in selected:
        unique[path.relative_to(root).as_posix()] = path
    return [unique[key] for key in sorted(unique)]


def wheel_files(root: Path) -> list[Path]:
    wheel_dir = root / "wheel"
    skipped = {"README.md", "SHA256SUMS"}
    files = []
    for path in sorted(wheel_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(wheel_dir).as_posix()
        if rel in skipped:
            continue
        files.append(path)
    return files


def write_entry(archive: zipfile.ZipFile, arcname: str, path: Path, stored: bool) -> None:
    info = zipfile.ZipInfo(arcname, date_time=FIXED_DATE)
    info.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    with path.open("rb") as source, archive.open(info, "w") as target:
        shutil.copyfileobj(source, target, CHUNK)


def normalize_tag(version: str | None, tag: str | None) -> str:
    if tag:
        if not tag.startswith(TAG_PREFIX):
            raise SystemExit(f"error: tag must start with {TAG_PREFIX!r}: {tag}")
        return tag
    if not version:
        raise SystemExit("error: provide --version (e.g. 0.1.0) or --tag")
    version = version[1:] if version.startswith("v") else version
    if version.startswith(TAG_PREFIX[1:]):
        version = version[len(TAG_PREFIX) - 1:]
    return f"{TAG_PREFIX}{version}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", help="release version, e.g. 0.1.0")
    parser.add_argument("--tag", help="full release tag, e.g. vllm-m1000-soc-patch-v0.1.1")
    parser.add_argument("--outdir", default=str(ROOT / "dist" / "full"),
                        help="output directory (default: <repo>/dist/full)")
    parser.add_argument("--root", default=str(ROOT), help="repository root (default: this checkout)")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    tag = normalize_tag(args.version, args.tag)
    outdir = Path(args.outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    wheelhouse = wheel_files(root)
    if not wheelhouse:
        raise SystemExit(f"error: no wheel files found under {root / 'wheel'}; unpack the wheelhouse first")
    wheels = [p for p in wheelhouse if p.suffix == ".whl"]
    if len(wheels) < 200:
        print(f"WARN: wheelhouse has {len(wheels)} wheels; v0.1.0 ships 206", file=sys.stderr)

    files = repo_files(root)
    total_bytes = sum(p.stat().st_size for p in files) + sum(p.stat().st_size for p in wheelhouse)

    repo_info = {
        "name": "vllm-patch-sources",
        "release": tag,
        "version": tag[len(TAG_PREFIX):],
        "platform": "MUSA aarch64 / CPython 3.12 (M1000 MQ50)",
        "bundle_kind": "tag",
        "commit": git_commit(root),
        "repo_files": [
            {"path": p.relative_to(root).as_posix(), "size": p.stat().st_size}
            for p in files
        ],
        "wheelhouse": {
            "wheels": len(wheels),
            "files": len(wheelhouse),
            "bytes": sum(p.stat().st_size for p in wheelhouse),
            "manifest": "wheel/SHA256SUMS",
        },
    }
    info_bytes = (json.dumps(repo_info, indent=2, sort_keys=True) + "\n").encode("utf-8")

    bundle = outdir / f"{tag}.zip"
    tmp = bundle.with_suffix(".zip.tmp")
    print(f"building {bundle}")
    print(f"  repo files: {len(files)}, wheelhouse files: {len(wheelhouse)}, "
          f"payload: {total_bytes / (1024 ** 3):.2f} GiB")
    with zipfile.ZipFile(tmp, "w", allowZip64=True) as archive:
        for path in files:
            write_entry(archive, path.relative_to(root).as_posix(), path, stored=False)
        for path in wheelhouse:
            write_entry(archive, path.relative_to(root).as_posix(), path, stored=True)
        info = zipfile.ZipInfo("RELEASE_INFO.json", date_time=FIXED_DATE)
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        archive.writestr(info, info_bytes, compresslevel=9)
    tmp.replace(bundle)

    checksum = sha256_file(bundle)
    checksum_file = outdir / f"{bundle.name}.sha256"
    checksum_file.write_text(f"{checksum}  {bundle.name}\n", encoding="utf-8")
    print(f"bundle:   {bundle} ({bundle.stat().st_size / (1024 ** 3):.2f} GiB)")
    print(f"sha256:   {checksum}")
    print(f"checksum: {checksum_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
