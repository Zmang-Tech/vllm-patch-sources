#!/usr/bin/env python3
"""Validate the repository before committing or publishing.

Checks (all hardware independent):
  * required files and directories exist
  * README.md / README.zh-CN.md are bilingual, reference the assets image and
    contain no broken relative Markdown/HTML links
  * every Markdown file under docs/ and the component READMEs has valid
    relative links and image references
  * wheel files match wheel/SHA256SUMS, their dist-info metadata agrees with the
    filename, and the archives are intact
  * source archive checksums are well-formed and list the expected files
  * patches are LF-only unified diffs with consistent hunk line counts and
    target the documented directories
  * model YAML configs parse (requires PyYAML in CI; skipped with a warning
    locally if PyYAML is missing)
  * shell scripts pass `bash -n` when bash is available
  * GitHub Actions workflow files parse as YAML (when PyYAML is available)

Exit code 0 when no error was found; warnings do not fail the run.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ERRORS: list[str] = []
WARNINGS: list[str] = []

REQUIRED_FILES = [
    "README.md",
    "README.zh-CN.md",
    "LICENSE",
    "CHANGELOG.md",
    ".gitignore",
    ".gitattributes",
    "docs/INSTALL.md",
    "docs/PATCHES.md",
    "docs/MODELS.md",
    "docs/BUILD.md",
    "docs/RELEASE.md",
    "docs/releases/v0.1.0.md",
    "docs/releases/v0.1.1.md",
    "constraints312.txt",
    "requirements312.txt",
    "musa_sdk/.musa_shim/new",
    "musa_sdk/.musa_shim/crt/host_defines.h",
    "patches/README.md",
    "models/README.md",
    "source_codes/README.md",
    "source_codes/SHA256SUMS",
    "wheel/README.md",
    "wheel/SHA256SUMS",
    "scripts/apply_patches.sh",
    "scripts/fetch_sources.sh",
    "scripts/build_wheels.sh",
    "scripts/validate_repo.py",
    "scripts/package_release.py",
    "scripts/package_tag_bundle.py",
    "scripts/publish_release.py",
    ".github/workflows/ci.yml",
    ".github/workflows/release.yml",
    ".github/workflows/verify-sources.yml",
]
REQUIRED_DIRS = [
    "assets",
    "docs",
    "models/configs/Qwen3-TTS-VoiceDesign",
    "patches/mate",
    "patches/vllm",
    "patches/vllm_musa",
    "patches/vllm_omni",
    "scripts",
    "source_codes",
    "wheel",
]
REQUIRED_ASSETS = ["assets/qwen3_tts_voice_design_omni.png"]
EXPECTED_SOURCES = [
    "mate.tar.gz",
    "vllm-musa-v028.tar.gz",
    "vllm-omni-v028.tar.gz",
]
PATCH_GROUPS = {
    "mate": ["mate/"],
    "vllm": ["vllm/"],
    "vllm_musa": ["vllm_musa/", "pyproject.toml"],
    "vllm_omni": ["vllm_omni/"],
}
# Key project wheels that must appear in wheel/SHA256SUMS (the wheelhouse itself
# is distributed as the release tag bundle, so the files are optional locally).
KEY_WHEELS = {
    "mate": "mate-0.2.7-py3-none-any.whl",
    "mate-mubin": "mate_mubin-0.2.7-py3-none-any.whl",
    "vllm": "vllm-0.28.1.dev0+g2cf0a6915.d20261210.empty-cp312-cp312-linux_aarch64.whl",
    "vllm-musa": "vllm_musa-0.1.28-cp312-cp312-linux_aarch64.whl",
    "vllm-omni": "vllm_omni-0.28.0+musa-py3-none-any.whl",
}
RELEASE_TAG = "vllm-m1000-soc-patch-v0.1.1"
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_LINK_RE = re.compile(r"""<(?:img|a|source)\b[^>]*?(?:src|href)=["']([^"']+)["']""", re.IGNORECASE)
FENCE_RE = re.compile(r"^```")


def err(message: str) -> None:
    ERRORS.append(message)


def warn(message: str) -> None:
    WARNINGS.append(message)


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def check_layout() -> None:
    for name in REQUIRED_FILES:
        if not (ROOT / name).is_file():
            err(f"missing required file: {name}")
    for name in REQUIRED_DIRS:
        if not (ROOT / name).is_dir():
            err(f"missing required directory: {name}")
    for name in REQUIRED_ASSETS:
        if not (ROOT / name).is_file():
            err(f"missing documentation asset: {name}")


def markdown_files() -> list[Path]:
    files = [ROOT / "README.md", ROOT / "README.zh-CN.md", ROOT / "CHANGELOG.md"]
    files += sorted((ROOT / "docs").rglob("*.md"))
    files += [ROOT / "patches/README.md", ROOT / "models/README.md",
              ROOT / "source_codes/README.md", ROOT / "wheel/README.md"]
    return [p for p in files if p.is_file()]


def strip_code(text: str) -> str:
    """Remove fenced code blocks and inline code so links inside them are ignored."""
    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if FENCE_RE.match(line.strip()):
            in_fence = not in_fence
            out.append("")
            continue
        if in_fence:
            out.append("")
            continue
        out.append(re.sub(r"`[^`]*`", "", line))
    return "\n".join(out)


def check_relative_link(source: Path, target: str) -> None:
    if target.startswith(("http://", "https://", "mailto:", "#", "tel:")):
        return
    if target.startswith("/"):
        err(f"{rel(source)}: absolute link is not portable: {target}")
        return
    clean = target.split("#", 1)[0].split("?", 1)[0]
    if not clean:
        return
    resolved = (source.parent / clean).resolve()
    try:
        resolved.relative_to(ROOT.resolve())
    except ValueError:
        err(f"{rel(source)}: link escapes the repository: {target}")
        return
    if not resolved.exists():
        err(f"{rel(source)}: broken relative link: {target}")


def check_markdown_links() -> None:
    for md in markdown_files():
        text = strip_code(md.read_text(encoding="utf-8", errors="replace"))
        for match in MD_LINK_RE.finditer(text):
            check_relative_link(md, match.group(1).strip())
        for match in HTML_LINK_RE.finditer(text):
            check_relative_link(md, match.group(1).strip())


def check_readme_bilingual() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    readme_zh = (ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
    if "README.zh-CN.md" not in readme:
        err("README.md does not link to README.zh-CN.md")
    if "README.md" not in readme_zh:
        err("README.zh-CN.md does not link back to README.md")
    for name, text in (("README.md", readme), ("README.zh-CN.md", readme_zh)):
        if "assets/qwen3_tts_voice_design_omni.png" not in text:
            err(f"{name} does not reference the documentation screenshot")
        if RELEASE_TAG not in text:
            err(f"{name} does not reference the current release tag ({RELEASE_TAG})")


def read_checksums(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            err(f"{rel(path)}: malformed checksum line: {line!r}")
            continue
        result[parts[1].strip()] = parts[0]
    return result


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


WHEEL_RE = re.compile(
    r"^(?P<name>[^-]+)-(?P<version>[^-]+)(?:-(?P<build>\d[^-]*))?"
    r"-(?P<py>[^-]+)-(?P<abi>[^-]+)-(?P<plat>[^-]+)\.whl$"
)


def check_wheel_metadata(wheel: Path) -> None:
    match = WHEEL_RE.match(wheel.name)
    if not match:
        err(f"wheel/{wheel.name}: cannot parse wheel filename")
        return
    if match.group("py") not in {"cp310", "cp311", "cp312", "py3"}:
        err(f"wheel/{wheel.name}: unexpected compatibility tag {match.group('py')}")
    try:
        with zipfile.ZipFile(wheel) as archive:
            metadata_names = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
            if not metadata_names:
                err(f"wheel/{wheel.name}: missing dist-info/METADATA")
                return
            metadata = archive.read(metadata_names[0]).decode("utf-8", "replace")
    except zipfile.BadZipFile:
        err(f"wheel/{wheel.name}: not a valid zip archive")
        return
    fields = {}
    for line in metadata.splitlines():
        if not line.strip():
            break
        if ": " in line:
            key, value = line.split(": ", 1)
            fields.setdefault(key, value)
    dist_name = fields.get("Name", "")
    dist_version = fields.get("Version", "")
    if dist_name.replace("_", "-").lower() != match.group("name").replace("_", "-").lower():
        err(f"wheel/{wheel.name}: METADATA name {dist_name!r} != filename name")
    if dist_version != match.group("version"):
        err(f"wheel/{wheel.name}: METADATA version {dist_version!r} != filename version")


LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/v1"


def is_lfs_pointer(path: Path) -> bool:
    """True when a checkout left a Git LFS pointer instead of the real file."""
    try:
        with path.open("rb") as handle:
            return handle.read(64).startswith(LFS_POINTER_PREFIX)
    except OSError:
        return False


def check_lfs_config() -> None:
    attributes = ROOT / ".gitattributes"
    if not attributes.is_file():
        err("missing .gitattributes (the wheelhouse must be tracked with Git LFS)")
        return
    text = attributes.read_text(encoding="utf-8")
    for pattern in ("wheel/*.whl", "wheel/libs/**"):
        if pattern not in text or "filter=lfs" not in text.split(pattern, 1)[1].split("\n", 1)[0]:
            err(f".gitattributes: {pattern} is not tracked with Git LFS (filter=lfs)")


def check_wheels() -> None:
    """Validate the tracked wheelhouse manifest.

    The wheel binaries are tracked through Git LFS: a plain checkout contains LFS
    pointers, while a `git lfs pull` checkout contains the real files. Pointer
    files are accepted and skipped for hash/metadata verification; real files are
    verified against the manifest.
    """
    wheel_dir = ROOT / "wheel"
    checksums = read_checksums(wheel_dir / "SHA256SUMS")
    if not checksums:
        err("wheel/SHA256SUMS is empty")
        return
    if len(checksums) < 200:
        warn(f"wheel/SHA256SUMS lists {len(checksums)} files; the v0.1.0 wheelhouse has 208")
    for name in KEY_WHEELS.values():
        if name not in checksums:
            err(f"wheel/SHA256SUMS is missing the key wheel {name}")
    for name in checksums:
        parts = Path(name).parts
        if name.startswith("/") or ".." in parts:
            err(f"wheel/SHA256SUMS: unsafe path {name!r}")
            continue
        if not (name.endswith(".whl") or parts[0] == "libs"):
            err(f"wheel/SHA256SUMS: unexpected non-wheel entry {name!r}")
    missing_local = 0
    pointers = 0
    for name, digest in checksums.items():
        local = wheel_dir / name
        if not local.is_file():
            missing_local += 1
            continue
        if is_lfs_pointer(local):
            pointers += 1
            continue
        if sha256(local) != digest:
            err(f"wheel/{name}: sha256 does not match wheel/SHA256SUMS")
    if missing_local:
        warn(f"{missing_local} wheelhouse file(s) are not present locally (expected in CI)")
    if pointers:
        warn(f"{pointers} wheelhouse file(s) are Git LFS pointers; "
             f"hash/metadata verification skipped (run `git lfs pull --include=\"wheel/**\"`)")
    for name in KEY_WHEELS.values():
        local = wheel_dir / name
        if local.is_file() and not is_lfs_pointer(local):
            check_wheel_metadata(local)


def check_source_checksums() -> None:
    path = ROOT / "source_codes" / "SHA256SUMS"
    checksums = read_checksums(path)
    for expected in EXPECTED_SOURCES:
        if expected not in checksums:
            err(f"source_codes/SHA256SUMS is missing {expected}")
    for name in checksums:
        if name not in EXPECTED_SOURCES:
            warn(f"source_codes/SHA256SUMS contains unexpected file: {name}")
        present = ROOT / "source_codes" / name
        if present.is_file():
            if sha256(present) != checksums[name]:
                err(f"source_codes/{name}: sha256 does not match source_codes/SHA256SUMS")
        else:
            # Archives are release assets, not committed files: absence is expected.
            pass


HUNK_RE = re.compile(r"^@@ -(?P<old_start>\d+)(?:,(?P<old_count>\d+))? \+(?P<new_start>\d+)(?:,(?P<new_count>\d+))? @@")


def check_patch(path: Path, expected_prefixes: list[str]) -> None:
    raw = path.read_bytes()
    if b"\r\n" in raw:
        err(f"{rel(path)}: contains CRLF line endings")
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    if not lines or not (lines[0].startswith("diff --git ") or lines[0].startswith("--- ")):
        err(f"{rel(path)}: does not start with a unified diff header")
        return
    if "@@" not in text:
        err(f"{rel(path)}: contains no hunk header")
        return
    targets: list[str] = []
    for line in lines:
        if line.startswith("+++ "):
            target = line[4:].strip()
            if target.startswith("b/"):
                target = target[2:]
            if target != "/dev/null":
                targets.append(target)
    if not targets:
        err(f"{rel(path)}: no target file in diff header")
    for target in targets:
        if not any(target.startswith(prefix) for prefix in expected_prefixes):
            err(f"{rel(path)}: target {target!r} does not match {expected_prefixes}")
    hunk: dict[str, int] | None = None
    old = new = 0

    def finish_hunk() -> None:
        nonlocal hunk, old, new
        if hunk is None:
            return
        if old != hunk["old"] or new != hunk["new"]:
            err(
                f"{rel(path)}: hunk line count mismatch in {hunk['header']!r} "
                f"(expected {hunk['old']}/{hunk['new']}, counted {old}/{new})"
            )
        hunk = None

    for line in lines:
        match = HUNK_RE.match(line)
        if match:
            finish_hunk()
            old_count = int(match.group("old_count") or 1)
            new_count = int(match.group("new_count") or 1)
            hunk = {"old": old_count, "new": new_count, "header": line}
            old = new = 0
            continue
        if hunk is None:
            continue
        if line.startswith(" "):
            old += 1
            new += 1
        elif line.startswith("+"):
            new += 1
        elif line.startswith("-"):
            old += 1
        elif line.startswith("\\"):
            continue
    finish_hunk()


def check_patches() -> None:
    for group, prefixes in PATCH_GROUPS.items():
        directory = ROOT / "patches" / group
        patches = sorted(directory.glob("*.patch"))
        if not patches:
            err(f"patches/{group}: no patches found")
        for patch in patches:
            check_patch(patch, prefixes)


def check_yaml() -> None:
    try:
        import yaml  # type: ignore
    except ImportError:
        warn("PyYAML is not installed; skipping YAML checks")
        return
    for config in sorted((ROOT / "models" / "configs").rglob("*.yaml")):
        try:
            data = yaml.safe_load(config.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            err(f"{rel(config)}: invalid YAML: {exc}")
            continue
        if not isinstance(data, dict):
            err(f"{rel(config)}: expected a mapping at the top level")
            continue
        stages = data.get("stages")
        if not isinstance(stages, list) or not stages:
            err(f"{rel(config)}: missing non-empty 'stages' list")
        else:
            for index, stage in enumerate(stages):
                if not isinstance(stage, dict) or "stage_id" not in stage:
                    err(f"{rel(config)}: stage {index} has no stage_id")
    for workflow in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        try:
            yaml.safe_load(workflow.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            err(f"{rel(workflow)}: invalid YAML: {exc}")


def check_shell_scripts() -> None:
    if shutil.which("bash") is None:
        warn("bash is not available; skipping shell syntax checks")
        return
    for script in sorted((ROOT / "scripts").glob("*.sh")):
        result = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
        if result.returncode != 0:
            err(f"{rel(script)}: bash -n failed: {result.stderr.strip()}")
    for script in sorted((ROOT / "scripts").glob("*.sh")):
        if not os.access(script, os.X_OK):
            warn(f"{rel(script)}: is not executable (chmod +x when committing from Linux)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quiet", action="store_true", help="only print errors and warnings")
    args = parser.parse_args()

    check_layout()
    check_readme_bilingual()
    check_markdown_links()
    check_lfs_config()
    check_wheels()
    check_source_checksums()
    check_patches()
    check_yaml()
    check_shell_scripts()

    for warning in WARNINGS:
        print(f"WARN  {warning}")
    for error in ERRORS:
        print(f"ERROR {error}")
    if not args.quiet:
        manifest_entries = len(read_checksums(ROOT / "wheel" / "SHA256SUMS"))
        print()
        print(f"checked: {len(markdown_files())} markdown files, "
              f"{manifest_entries} wheelhouse entries, "
              f"{len(list((ROOT / 'patches').rglob('*.patch')))} patches")
    if ERRORS:
        print(f"RESULT: FAILED ({len(ERRORS)} error(s), {len(WARNINGS)} warning(s))")
        return 1
    print(f"RESULT: OK ({len(WARNINGS)} warning(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
