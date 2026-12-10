#!/usr/bin/env python3
"""Create/update the GitHub release for a tag and upload its assets.

Uses only the standard library. The token comes from ``--token`` or the
``GITHUB_TOKEN`` / ``GH_TOKEN`` environment variable and needs ``contents:
write`` permission on the repository.

Typical use (the source archives and the offline wheelhouse are not in git, so
they are uploaded separately from a machine that has them):

    export GITHUB_TOKEN=...
    python scripts/publish_release.py --tag vllm-m1000-soc-patch-v0.1.1 --sources-only \
        --extra dist/full/vllm-m1000-soc-patch-v0.1.1.zip \
        --extra dist/full/vllm-m1000-soc-patch-v0.1.1.zip.sha256

Full release (repo bundle + checksums + sources + extras):

    python scripts/publish_release.py --tag vllm-m1000-soc-patch-v0.1.1 \
        --extra dist/full/vllm-m1000-soc-patch-v0.1.1.zip \
        --extra dist/full/vllm-m1000-soc-patch-v0.1.1.zip.sha256

Use ``--dry-run`` to print the plan without touching the network.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPO = "Zmang-Tech/vllm-patch-sources"
TAG_PREFIX = "vllm-m1000-soc-patch-v"
API_HOST = "api.github.com"
UPLOAD_HOST = "uploads.github.com"
CHUNK = 1024 * 1024


def log(message: str) -> None:
    print(message, flush=True)


class GitHub:
    def __init__(self, token: str, repo: str) -> None:
        self.token = token
        self.repo = repo

    def _request(self, method: str, host: str, path: str, body: bytes | None = None,
                 content_type: str | None = None, accept: str = "application/vnd.github+json") -> tuple[int, bytes]:
        headers = {
            "Authorization": f"token {self.token}",
            "User-Agent": "vllm-patch-sources-release-script",
            "Accept": accept,
        }
        if body is not None:
            headers["Content-Type"] = content_type or "application/json"
            headers["Content-Length"] = str(len(body))
        last_error: Exception | None = None
        for attempt in range(1, 4):
            connection = http.client.HTTPSConnection(host, timeout=120)
            try:
                connection.request(method, path, body=body, headers=headers)
                response = connection.getresponse()
                data = response.read()
                if response.status in {429, 500, 502, 503, 504} and attempt < 3:
                    wait = 2 * attempt
                    log(f"    HTTP {response.status}; retrying in {wait}s")
                    time.sleep(wait)
                    continue
                return response.status, data
            except OSError as exc:  # network hiccup
                last_error = exc
                if attempt < 3:
                    wait = 2 * attempt
                    log(f"    network error ({exc}); retrying in {wait}s")
                    time.sleep(wait)
                    continue
                raise
            finally:
                connection.close()
        raise RuntimeError(f"request failed after retries: {last_error}")

    def api(self, method: str, path: str, payload: dict | None = None) -> tuple[int, dict | list | None]:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        status, data = self._request(method, API_HOST, path, body=body)
        parsed = json.loads(data.decode("utf-8")) if data else None
        return status, parsed

    def upload(self, release_id: int, file_path: Path, asset_name: str | None = None) -> dict:
        name = asset_name or file_path.name
        size = file_path.stat().st_size
        quoted = urllib.parse.quote(name, safe="")
        path = f"/repos/{self.repo}/releases/{release_id}/assets?name={quoted}"
        log(f"  upload {name} ({size / (1024 * 1024):.1f} MiB)")
        connection = http.client.HTTPSConnection(UPLOAD_HOST, timeout=600)
        try:
            connection.putrequest("POST", path)
            connection.putheader("Authorization", f"token {self.token}")
            connection.putheader("User-Agent", "vllm-patch-sources-release-script")
            connection.putheader("Accept", "application/vnd.github+json")
            connection.putheader("Content-Type", "application/octet-stream")
            connection.putheader("Content-Length", str(size))
            connection.endheaders()
            sent = 0
            next_report = 0
            with file_path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(CHUNK), b""):
                    connection.send(chunk)
                    sent += len(chunk)
                    if sent >= next_report:
                        log(f"    {sent / (1024 * 1024):.1f} / {size / (1024 * 1024):.1f} MiB")
                        next_report += 128 * 1024 * 1024
            response = connection.getresponse()
            data = response.read()
            if response.status not in {200, 201}:
                raise RuntimeError(f"upload failed for {name}: HTTP {response.status}: {data[:500]!r}")
            return json.loads(data.decode("utf-8"))
        finally:
            connection.close()


def find_release(gh: GitHub, tag: str) -> dict | None:
    status, payload = gh.api("GET", f"/repos/{gh.repo}/releases/tags/{urllib.parse.quote(tag)}")
    if status == 200 and isinstance(payload, dict):
        return payload
    if status == 404:
        return None
    raise RuntimeError(f"cannot query release for {tag}: HTTP {status}")


def ensure_release(gh: GitHub, tag: str, notes: str) -> dict:
    existing = find_release(gh, tag)
    if existing:
        log(f"release exists: id={existing['id']} url={existing.get('html_url')}")
        return existing
    log(f"creating release {tag}")
    payload = {
        "tag_name": tag,
        "name": tag,
        "body": notes,
        "draft": False,
        "prerelease": False,
        "generate_release_notes": False,
    }
    status, created = gh.api("POST", f"/repos/{gh.repo}/releases", payload)
    if status not in {201} or not isinstance(created, dict):
        raise RuntimeError(f"creating release failed: HTTP {status}: {created}")
    log(f"created release: id={created['id']} url={created.get('html_url')}")
    return created


def existing_assets(gh: GitHub, release_id: int) -> dict[str, dict]:
    status, payload = gh.api("GET", f"/repos/{gh.repo}/releases/{release_id}/assets?per_page=100")
    if status != 200 or not isinstance(payload, list):
        raise RuntimeError(f"cannot list assets: HTTP {status}")
    return {asset["name"]: asset for asset in payload}


def delete_asset(gh: GitHub, asset_id: int, name: str) -> None:
    log(f"  delete existing asset {name}")
    status, _ = gh.api("DELETE", f"/repos/{gh.repo}/releases/assets/{asset_id}")
    if status not in {204, 200}:
        raise RuntimeError(f"cannot delete asset {name}: HTTP {status}")


def plan_assets(root: Path, tag: str, sources_only: bool,
                extras: list[Path] | None = None) -> list[tuple[Path, str]]:
    """Return (local path, asset name) pairs.

    Release asset names are unique, so the checksum files get a directory
    prefix (``wheelhouse-SHA256SUMS`` / ``source_codes-SHA256SUMS``). The
    wheelhouse itself is uploaded as a single tag bundle through ``--extra``
    (built by ``scripts/package_tag_bundle.py``).
    """
    assets: list[tuple[Path, str]] = []
    sources = sorted((root / "source_codes").glob("*.tar.gz"))
    assets += [(path, path.name) for path in sources]
    if (root / "source_codes" / "SHA256SUMS").is_file():
        assets.append((root / "source_codes" / "SHA256SUMS", "source_codes-SHA256SUMS"))
    if (root / "wheel" / "SHA256SUMS").is_file():
        assets.append((root / "wheel" / "SHA256SUMS", "wheelhouse-SHA256SUMS"))
    if not sources_only:
        dist = root / "dist"
        for name in [f"{tag}-repo.zip", f"{tag}-repo.zip.sha256"]:
            if (dist / name).is_file():
                assets.append((dist / name, name))
    for extra in extras or []:
        path = Path(extra).expanduser().resolve()
        if not path.is_file():
            raise SystemExit(f"error: extra asset not found: {path}")
        assets.append((path, path.name))
    # Keep the first occurrence of each asset name (the caller controls order).
    unique: dict[str, tuple[Path, str]] = {}
    for path, name in assets:
        unique.setdefault(name, (path, name))
    return list(unique.values())


def load_notes(root: Path, tag: str) -> str:
    version = tag[len(TAG_PREFIX):] if tag.startswith(TAG_PREFIX) else tag
    candidate = root / "docs" / "releases" / f"v{version}.md"
    if candidate.is_file():
        return candidate.read_text(encoding="utf-8")
    log(f"WARN: release notes not found at {candidate}; using the tag as the body")
    return f"Release {tag}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tag", required=True, help="release tag, e.g. vllm-m1000-soc-patch-v0.1.1")
    parser.add_argument("--repo", default=DEFAULT_REPO, help=f"owner/name (default: {DEFAULT_REPO})")
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"),
                        help="GitHub token (default: GITHUB_TOKEN / GH_TOKEN)")
    parser.add_argument("--notes-file", help="release notes markdown (default: docs/releases/v<version>.md)")
    parser.add_argument("--root", default=str(ROOT), help="repository root (default: this checkout)")
    parser.add_argument("--sources-only", action="store_true",
                        help="upload the source archives + checksums only (plus any --extra assets)")
    parser.add_argument("--extra", action="append", default=[],
                        help="additional asset to upload (repeatable); use for dist/<tag>.zip and its checksum")
    parser.add_argument("--dry-run", action="store_true", help="print the plan without network access")
    args = parser.parse_args()

    if not re.fullmatch(re.escape(TAG_PREFIX) + r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", args.tag):
        raise SystemExit(f"error: unexpected tag format: {args.tag}")

    root = Path(args.root).resolve()
    notes = ""
    if args.notes_file:
        notes = Path(args.notes_file).read_text(encoding="utf-8")
    else:
        notes = load_notes(root, args.tag)
    assets = plan_assets(root, args.tag, args.sources_only, extras=args.extra)
    if not assets:
        raise SystemExit("error: no assets found to upload")

    log(f"repository: {args.repo}")
    log(f"tag:        {args.tag}")
    log(f"notes:      {len(notes)} bytes")
    log("assets:")
    for path, name in assets:
        log(f"  - {path.relative_to(root).as_posix()} -> asset {name} ({path.stat().st_size} bytes)")
    if args.dry_run:
        log("dry run: nothing uploaded")
        return 0
    if not args.token:
        raise SystemExit("error: no token; set GITHUB_TOKEN or pass --token")

    gh = GitHub(args.token, args.repo)
    release = ensure_release(gh, args.tag, notes)
    release_id = int(release["id"])
    current = existing_assets(gh, release_id)
    uploaded = 0
    for path, name in assets:
        if name in current:
            delete_asset(gh, int(current[name]["id"]), name)
        gh.upload(release_id, path, asset_name=name)
        uploaded += 1
    log(f"done: uploaded {uploaded} asset(s) to {release.get('html_url')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
