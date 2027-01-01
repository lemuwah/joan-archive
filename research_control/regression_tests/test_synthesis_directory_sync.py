#!/usr/bin/env python3
"""Regression tests for filesystem directory-entry durability."""

import importlib.util
import os
import stat
import tempfile
from pathlib import Path
from unittest.mock import patch

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "tools/synthesis_workflow/synthesize_legacy_pages.py"
)

spec = importlib.util.spec_from_file_location("synthesis_directory_sync_test", SCRIPT)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Cannot load synthesis script: {SCRIPT}")

synthesis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(synthesis)


def test_atomic_replace_publishes_intended_bytes():
    """Atomic replacement must publish the complete new file on every platform."""
    with tempfile.TemporaryDirectory(prefix="synthesis-dir-sync-") as temp:
        target = Path(temp) / "ledger.jsonl"
        target.write_bytes(b"old\n")

        synthesis._write_bytes_atomically(target, b"new\n")

        if target.read_bytes() != b"new\n":
            raise AssertionError("Atomic replacement did not publish intended bytes")


def test_parent_directory_is_synced_on_posix():
    """POSIX atomic replacement must fsync the containing directory."""
    if os.name == "nt":
        return

    with tempfile.TemporaryDirectory(prefix="synthesis-dir-sync-") as temp:
        root = Path(temp)
        target = root / "ledger.jsonl"
        target.write_bytes(b"old\n")
        real_fsync = os.fsync
        synced_directories = []

        def observe_fsync(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                synced_directories.append(True)
            return real_fsync(fd)

        with patch.object(synthesis.os, "fsync", side_effect=observe_fsync):
            synthesis._write_bytes_atomically(target, b"new\n")

        if target.read_bytes() != b"new\n":
            raise AssertionError("Atomic replacement did not publish intended bytes")
        if not synced_directories:
            raise AssertionError(
                "Atomic replacement did not fsync its parent directory"
            )


def test_directory_sync_is_skipped_on_windows():
    """The Windows implementation intentionally skips directory fsync."""
    with (
        patch.object(synthesis.os, "name", "nt"),
        patch.object(synthesis.os, "open") as open_mock,
        patch.object(synthesis.os, "fsync") as fsync_mock,
    ):
        synthesis._fsync_directory(Path("unused-directory"))

    open_mock.assert_not_called()
    fsync_mock.assert_not_called()


def main():
    test_atomic_replace_publishes_intended_bytes()
    test_parent_directory_is_synced_on_posix()
    test_directory_sync_is_skipped_on_windows()
    print("SYNTHESIS DIRECTORY SYNC TESTS: PASS")


if __name__ == "__main__":
    main()
