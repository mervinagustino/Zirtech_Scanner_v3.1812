#!/usr/bin/env python3
"""Build and package the Zirtech Scanner Flutter Windows release."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path


def run(command: list[str], cwd: Path, *, check: bool = True) -> int:
    print("\n> " + subprocess.list2cmdline(command), flush=True)
    try:
        result = subprocess.run(command, cwd=cwd, check=False)
    except FileNotFoundError as exc:
        print(f"ERROR: Could not start {command[0]}: {exc}", file=sys.stderr)
        return 127
    if check and result.returncode != 0:
        raise RuntimeError(f"Command failed with exit code {result.returncode}: {command[0]}")
    return result.returncode


def app_version(pubspec: Path) -> str:
    text = pubspec.read_text(encoding="utf-8")
    match = re.search(r"^version:\s*['\"]?([0-9]+\.[0-9]+)(?:\.[0-9]+)?", text, re.MULTILINE)
    return match.group(1) if match else "3.18"


def main() -> int:
    if sys.platform != "win32":
        print("ERROR: This script must run on Windows to compile a Windows .exe.", file=sys.stderr)
        print("Use Windows 10/11 with Flutter, Visual Studio C++ workload, and Windows SDK.", file=sys.stderr)
        return 2

    root = Path(__file__).resolve().parent
    app = root / "flutter_app"
    pubspec = app / "pubspec.yaml"
    if not pubspec.is_file() or not (app / "windows" / "CMakeLists.txt").is_file():
        print("ERROR: Flutter project files are missing. Extract the complete source ZIP first.", file=sys.stderr)
        return 2

    flutter = shutil.which("flutter")
    if not flutter:
        print("ERROR: Flutter was not found on PATH. Install Flutter for Windows and add flutter\\bin to PATH.", file=sys.stderr)
        return 2

    version = app_version(pubspec)
    print(f"Zirtech Scanner Windows release v{version}")
    print("Checking Flutter and Visual Studio toolchain. Android-only doctor warnings can be ignored here.")
    run([flutter, "doctor", "-v"], cwd=app, check=False)

    try:
        run([flutter, "pub", "get"], cwd=app)
        run([flutter, "build", "windows", "--release"], cwd=app)
    except RuntimeError as exc:
        print(f"\nBUILD FAILED: {exc}", file=sys.stderr)
        print("Confirm Visual Studio has the 'Desktop development with C++' workload and a Windows 10/11 SDK.", file=sys.stderr)
        return 1

    release_candidates = [
        app / "build" / "windows" / "x64" / "runner" / "Release",
        app / "build" / "windows" / "runner" / "Release",
    ]
    release_dir = next(
        (candidate for candidate in release_candidates if candidate.is_dir() and list(candidate.glob("*.exe"))),
        None,
    )
    if release_dir is None:
        print("ERROR: Flutter build finished but the Windows Release folder/EXE was not found.", file=sys.stderr)
        return 1

    dist = root / "dist"
    package_name = f"Zirtech_Scanner_Windows_v{version}"
    package_dir = dist / package_name
    zip_path = dist / f"{package_name}.zip"
    dist.mkdir(parents=True, exist_ok=True)
    package_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(release_dir, package_dir, dirs_exist_ok=True)

    exe_files = sorted(package_dir.glob("*.exe"))
    if not exe_files:
        print("ERROR: No .exe was copied into the package folder.", file=sys.stderr)
        return 1

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
        for path in sorted(package_dir.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(package_dir))

    print("\nBUILD SUCCEEDED")
    print(f"Executable: {exe_files[0]}")
    print(f"Complete app folder: {package_dir}")
    print(f"Shareable ZIP: {zip_path}")
    print("Note: distribute the whole folder or ZIP; Flutter apps require their DLLs and data folder, not only the EXE.")
    try:
        os.startfile(dist)  # type: ignore[attr-defined]
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
