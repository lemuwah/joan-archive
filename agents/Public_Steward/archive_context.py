"""Read-only inventory of files in the Joan Archive repository."""

import hashlib
import os
from pathlib import Path


def _sha256_file(path, chunk_size=1024 * 1024):
    """Hash a regular file incrementally, without loading it all into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def build_inventory(repository_root, max_hash_bytes=64 * 1024 * 1024):
    """Return a deterministic, read-only inventory of repository files.

    Symbolic links are recorded but never followed. File contents are not
    interpreted or included in the inventory.
    """
    if max_hash_bytes < 0:
        raise ValueError("max_hash_bytes must not be negative")

    root = Path(repository_root).resolve(strict=True)

    if not root.is_dir():
        raise NotADirectoryError(str(root))

    entries = []
    errors = []

    def record_error(error):
        errors.append({
            "path": str(getattr(error, "filename", "") or ""),
            "error": type(error).__name__,
            "message": str(error),
        })

    for current, directories, filenames in os.walk(
        root,
        topdown=True,
        followlinks=False,
        onerror=record_error,
    ):
        current_path = Path(current)
        retained_directories = []

        for name in sorted(directories):
            path = current_path / name
            relative = path.relative_to(root).as_posix()

            if path.is_symlink():
                entries.append({
                    "path": relative,
                    "kind": "symlink",
                    "status": "not_followed",
                    "size_bytes": None,
                    "sha256": None,
                })
            else:
                retained_directories.append(name)

        directories[:] = retained_directories

        for name in sorted(filenames):
            path = current_path / name
            relative = path.relative_to(root).as_posix()

            try:
                if path.is_symlink():
                    entries.append({
                        "path": relative,
                        "kind": "symlink",
                        "status": "not_followed",
                        "size_bytes": None,
                        "sha256": None,
                    })
                    continue

                file_stat = path.stat()

                if not path.is_file():
                    entries.append({
                        "path": relative,
                        "kind": "other",
                        "status": "not_hashed",
                        "size_bytes": file_stat.st_size,
                        "sha256": None,
                    })
                    continue

                if file_stat.st_size > max_hash_bytes:
                    entries.append({
                        "path": relative,
                        "kind": "file",
                        "status": "not_hashed_size_limit",
                        "size_bytes": file_stat.st_size,
                        "sha256": None,
                    })
                    continue

                entries.append({
                    "path": relative,
                    "kind": "file",
                    "status": "hashed",
                    "size_bytes": file_stat.st_size,
                    "sha256": _sha256_file(path),
                })

            except OSError as error:
                errors.append({
                    "path": relative,
                    "error": type(error).__name__,
                    "message": str(error),
                })

    entries.sort(key=lambda item: item["path"])
    errors.sort(key=lambda item: item["path"])

    return {
        "schema_version": 1,
        "entries": entries,
        "errors": errors,
        "summary": {
            "files": sum(item["kind"] == "file" for item in entries),
            "symlinks": sum(item["kind"] == "symlink" for item in entries),
            "other": sum(item["kind"] == "other" for item in entries),
            "errors": len(errors),
        },
    }