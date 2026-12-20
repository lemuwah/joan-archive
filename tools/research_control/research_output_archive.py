"""Discover and preserve approved research-output changes.

This module does not assign evidentiary status and never modifies source files.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath


class ArchiveSafetyError(RuntimeError):
    """Raised when an archive cannot be safely constructed or verified."""


def load_registry(path: Path) -> dict:
    registry = json.loads(Path(path).read_text(encoding="utf-8"))

    if registry.get("schema_version") != 1:
        raise ArchiveSafetyError("Unsupported registry schema version.")

    artifacts = registry.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise ArchiveSafetyError("Registry must contain artifact entries.")

    seen_ids = set()
    seen_paths = set()

    for item in artifacts:
        artifact_id = item.get("id")
        raw_path = item.get("path")

        if not isinstance(artifact_id, str) or not artifact_id:
            raise ArchiveSafetyError("Every registry entry needs an ID.")
        if artifact_id in seen_ids:
            raise ArchiveSafetyError(f"Duplicate registry ID: {artifact_id}")
        seen_ids.add(artifact_id)

        if not isinstance(raw_path, str) or not raw_path:
            raise ArchiveSafetyError("Every registry entry needs a path.")

        path = PurePosixPath(raw_path)
        if path.is_absolute() or ".." in path.parts or "\\" in raw_path:
            raise ArchiveSafetyError(f"Unsafe registry path: {raw_path}")
        if raw_path in seen_paths:
            raise ArchiveSafetyError(f"Duplicate registry path: {raw_path}")
        seen_paths.add(raw_path)

    limit = registry.get("limits", {}).get("max_file_size_bytes")
    if not isinstance(limit, int) or limit < 1:
        raise ArchiveSafetyError("Invalid per-file size limit.")

    archive_config = registry.get("archive")
    if not isinstance(archive_config, dict):
        raise ArchiveSafetyError("Registry archive settings are missing.")

    manifest_name = archive_config.get("manifest_name")
    if not isinstance(manifest_name, str) or not manifest_name:
        raise ArchiveSafetyError("Registry needs a manifest name.")

    manifest_path = PurePosixPath(manifest_name)
    if (
        manifest_path.is_absolute()
        or ".." in manifest_path.parts
        or "\\" in manifest_name
        or manifest_path.as_posix() != manifest_name
    ):
        raise ArchiveSafetyError(
            f"Unsafe archive manifest name: {manifest_name}"
        )

    for registered_name in seen_paths:
        registered_path = PurePosixPath(registered_name)
        if (
            manifest_path == registered_path
            or manifest_path in registered_path.parents
            or registered_path in manifest_path.parents
        ):
            raise ArchiveSafetyError(
                f"Manifest name overlaps registered path: {manifest_name}"
            )

    if archive_config.get("hash_algorithm") != "sha256":
        raise ArchiveSafetyError("Only SHA-256 is supported.")

    return registry


def _git(root: Path, *args: str) -> bytes:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return result.stdout


def _registry_roots(registry: dict) -> list[str]:
    return [item["path"].rstrip("/") for item in registry["artifacts"]]


def _matches_registry(path: str, roots: list[str]) -> bool:
    return any(path == root or path.startswith(root + "/") for root in roots)


def _validate_relative_path(path: str) -> None:
    candidate = PurePosixPath(path)
    if (
        not path
        or candidate.is_absolute()
        or ".." in candidate.parts
        or "\\" in path
    ):
        raise ArchiveSafetyError(f"Unsafe candidate path: {path}")


def discover_changes(repo_root: Path, registry: dict) -> dict:
    """Discover HEAD-relative changes and ignored paths within registry roots."""
    root = Path(repo_root).resolve()
    roots = _registry_roots(registry)

    if not roots:
        raise ArchiveSafetyError("No registered paths.")

    diff = _git(
        root, "diff", "--name-status", "--no-renames", "-z", "HEAD",
        "--", *roots
    ).decode("utf-8", errors="surrogateescape").split("\0")

    entries = {}

    # --name-status -z emits alternating status and path fields.
    if diff and diff[-1] == "":
        diff.pop()
    if len(diff) % 2:
        raise ArchiveSafetyError("Could not parse Git change inventory.")

    for status, path in zip(diff[0::2], diff[1::2]):
        _validate_relative_path(path)
        if _matches_registry(path, roots):
            entries[path] = status

    untracked = _git(
        root, "ls-files", "--others", "--exclude-standard", "-z", "--", *roots
    ).decode("utf-8", errors="surrogateescape").split("\0")

    for path in untracked:
        if not path:
            continue
        _validate_relative_path(path)
        if _matches_registry(path, roots):
            entries.setdefault(path, "UNTRACKED")

    ignored = _git(
        root, "ls-files", "--others", "--ignored", "--exclude-standard",
        "-z", "--", *roots
    ).decode("utf-8", errors="surrogateescape").split("\0")

    ignored_paths = sorted({
        path for path in ignored
        if path and _matches_registry(path, roots)
    })

    return {
        "entries": [
            {"path": path, "status": entries[path]}
            for path in sorted(entries)
        ],
        "ignored_paths": ignored_paths,
    }


def _safe_source(root: Path, relative_path: str) -> Path:
    _validate_relative_path(relative_path)
    source = root.joinpath(*PurePosixPath(relative_path).parts)

    # Reject symlinks in every component, including the final file.
    current = root
    for part in PurePosixPath(relative_path).parts:
        current = current / part
        if current.is_symlink():
            raise ArchiveSafetyError(f"Symlink candidate prohibited: {relative_path}")

    resolved = source.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ArchiveSafetyError(f"Path escapes repository: {relative_path}") from exc

    return source


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_archive(archive_path: Path, manifest: dict) -> None:
    """Verify member names and every included file's size and SHA-256."""
    expected = {
        item["path"]: item
        for item in manifest["entries"]
        if item["contents_included"]
    }
    manifest_name = manifest["manifest_name"]

    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        names = [member.name for member in members]

        if len(names) != len(set(names)):
            raise ArchiveSafetyError("Archive contains duplicate members.")

        if set(names) != set(expected) | {manifest_name}:
            raise ArchiveSafetyError("Archive members do not match the manifest.")

        embedded = archive.extractfile(manifest_name)
        if embedded is None:
            raise ArchiveSafetyError("Manifest missing from archive.")

        embedded_manifest = json.loads(embedded.read().decode("utf-8"))
        if embedded_manifest != manifest:
            raise ArchiveSafetyError("Embedded manifest does not match.")

        for path, record in expected.items():
            member = archive.getmember(path)
            if not member.isfile():
                raise ArchiveSafetyError(f"Non-regular archive member: {path}")

            content = archive.extractfile(member)
            if content is None:
                raise ArchiveSafetyError(f"Cannot read archive member: {path}")

            digest = hashlib.sha256()
            size = 0
            for chunk in iter(lambda: content.read(1024 * 1024), b""):
                size += len(chunk)
                digest.update(chunk)

            if size != record["size_bytes"]:
                raise ArchiveSafetyError(f"Size mismatch: {path}")
            if digest.hexdigest() != record["sha256"]:
                raise ArchiveSafetyError(f"SHA-256 mismatch: {path}")


def build_archive(
    repo_root: Path,
    registry: dict,
    discovery: dict,
    archive_path: Path,
) -> dict:
    """Build and verify an archive from an explicit discovery result.

    Existing archive destinations are never overwritten.
    """
    root = Path(repo_root).resolve()
    destination = Path(archive_path).resolve()

    # The builder independently enforces registry authority.
    registry_roots = _registry_roots(registry)
    ignored_paths = discovery.get("ignored_paths", [])

    for candidate in discovery.get("entries", []):
        relative_path = candidate["path"]
        _validate_relative_path(relative_path)
        if not _matches_registry(relative_path, registry_roots):
            raise ArchiveSafetyError(
                f"Unregistered archive candidate: {relative_path}"
            )

    for relative_path in ignored_paths:
        _validate_relative_path(relative_path)
        if not _matches_registry(relative_path, registry_roots):
            raise ArchiveSafetyError(
                f"Unregistered ignored path: {relative_path}"
            )

    destination.parent.mkdir(parents=True, exist_ok=True)

    if destination.exists():
        raise ArchiveSafetyError(f"Refusing to overwrite: {destination}")

    # Do not let the archive accidentally include itself as research output.
    for registered in registry_roots:
        registered_path = (root / registered).resolve()
        try:
            destination.relative_to(registered_path)
        except ValueError:
            continue
        raise ArchiveSafetyError("Archive destination is inside a registered path.")

    limit = registry["limits"]["max_file_size_bytes"]
    manifest_name = registry["archive"]["manifest_name"]
    records = []
    publish_safe = True

    for candidate in discovery.get("entries", []):
        relative_path = candidate["path"]
        status = candidate["status"]
        source = _safe_source(root, relative_path)

        record = {
            "path": relative_path,
            "status": status,
            "size_bytes": None,
            "sha256": None,
            "contents_included": False,
            "reason": None,
        }

        if status == "D":
            record["reason"] = "Deleted in working tree; deletion recorded."
        elif not source.exists():
            record["reason"] = "Candidate disappeared before packaging."
            publish_safe = False
        elif not source.is_file():
            record["reason"] = "Candidate is not a regular file."
            publish_safe = False
        else:
            record["size_bytes"] = source.stat().st_size
            record["sha256"] = _sha256(source)
            record["contents_included"] = True

            if record["size_bytes"] > limit:
                record["reason"] = "Included, but exceeds per-file publish limit."
                publish_safe = False

        records.append(record)

    manifest = {
        "schema_version": 1,
        "registry_version": registry["registry_version"],
        "hash_algorithm": "sha256",
        "max_file_size_bytes": limit,
        "manifest_name": manifest_name,
        "entries": records,
        "ignored_paths_not_included": sorted(ignored_paths),
        "publish_safe": publish_safe,
    }

    manifest_bytes = json.dumps(
        manifest, indent=2, sort_keys=True
    ).encode("utf-8")

    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix="research-archive-",
            suffix=".tar.gz",
            dir=destination.parent,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)

        with tarfile.open(temporary_path, "w:gz") as archive:
            for record in records:
                if not record["contents_included"]:
                    continue
                source = _safe_source(root, record["path"])
                archive.add(source, arcname=record["path"], recursive=False)

            info = tarfile.TarInfo(manifest_name)
            info.size = len(manifest_bytes)
            archive.addfile(info, io.BytesIO(manifest_bytes))

        verify_archive(temporary_path, manifest)

        # Recheck source bytes after packaging to detect changes during the run.
        for record in records:
            if not record["contents_included"]:
                continue
            source = _safe_source(root, record["path"])
            if (
                source.stat().st_size != record["size_bytes"]
                or _sha256(source) != record["sha256"]
            ):
                raise ArchiveSafetyError(
                    f"Source changed during packaging: {record['path']}"
                )

        if destination.exists():
            raise ArchiveSafetyError(f"Refusing to overwrite: {destination}")

        os.replace(temporary_path, destination)
        temporary_path = None

    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    return {
        "archive_path": str(destination),
        "entry_count": len(records),
        "included_file_count": sum(
            item["contents_included"] for item in records
        ),
        "ignored_path_count": len(manifest["ignored_paths_not_included"]),
        "publish_safe": publish_safe,
        "manifest": manifest,
    }
