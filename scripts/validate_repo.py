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
    "docs/releases/v0.0.1.md",
    "docs/releases/v0.0.2.md",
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
    "vllm_omni": ["vllm_omni/"],
}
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
        if "vllm-m1000-soc-patch-v0.0.2" not in text:
            err(f"{name} does not reference the current release tag")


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


def check_wheels() -> None:
    wheel_dir = ROOT / "wheel"
    checksums = read_checksums(wheel_dir / "SHA256SUMS")
    wheels = sorted(wheel_dir.glob("*.whl"))
    if len(wheels) != 4:
        warn(f"expected 4 wheels in wheel/, found {len(wheels)}")
    for wheel in wheels:
        if wheel.name not in checksums:
            err(f"wheel/SHA256SUMS is missing {wheel.name}")
        elif sha256(wheel) != checksums[wheel.name]:
            err(f"wheel/{wheel.name}: sha256 does not match wheel/SHA256SUMS")
        match = WHEEL_RE.match(wheel.name)
        if not match:
            err(f"wheel/{wheel.name}: cannot parse wheel filename")
            continue
        if match.group("py") not in {"cp310", "py3"}:
            err(f"wheel/{wheel.name}: expected cp310 or py3 compatibility tag")
        platform_tag = match.group("plat")
        if platform_tag not in {"any", "linux_aarch64"}:
            err(f"wheel/{wheel.name}: expected any or linux_aarch64 platform tag")
        try:
            with zipfile.ZipFile(wheel) as archive:
                bad = archive.testzip()
                if bad is not None:
                    err(f"wheel/{wheel.name}: corrupt member {bad}")
                metadata_names = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
                if not metadata_names:
                    err(f"wheel/{wheel.name}: missing dist-info/METADATA")
                    continue
                metadata = archive.read(metadata_names[0]).decode("utf-8", "replace")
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
                requires_python = fields.get("Requires-Python", "")
                if requires_python and "3.10" not in requires_python and "<3.15" not in requires_python:
                    warn(f"wheel/{wheel.name}: unexpected Requires-Python {requires_python!r}")
        except zipfile.BadZipFile:
            err(f"wheel/{wheel.name}: not a valid zip archive")
    for name in checksums:
        if not (wheel_dir / name).is_file():
            err(f"wheel/SHA256SUMS references missing file: {name}")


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
        print()
        print(f"checked: {len(markdown_files())} markdown files, "
              f"{len(list((ROOT / 'wheel').glob('*.whl')))} wheels, "
              f"{len(list((ROOT / 'patches').rglob('*.patch')))} patches")
    if ERRORS:
        print(f"RESULT: FAILED ({len(ERRORS)} error(s), {len(WARNINGS)} warning(s))")
        return 1
    print(f"RESULT: OK ({len(WARNINGS)} warning(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
