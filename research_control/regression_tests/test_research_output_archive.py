import hashlib
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path


MODULE_PATH = Path("tools/research_control/research_output_archive.py")
SPEC = importlib.util.spec_from_file_location("research_output_archive", MODULE_PATH)
archive_module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(archive_module)


def git(root, *args):
    subprocess.run(
        ["git", *args],
        cwd=root,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def make_repo(base):
    root = Path(base) / "repo"
    root.mkdir()

    git(root, "init")
    git(root, "config", "user.email", "archive-test@example.invalid")
    git(root, "config", "user.name", "Archive Regression Test")

    (root / "research_queue/results").mkdir(parents=True)
    (root / "research_control").mkdir(parents=True)

    (root / "research_queue/results/modified.txt").write_text(
        "original content\n", encoding="utf-8"
    )
    (root / "research_queue/results/deleted.txt").write_text(
        "to be deleted\n", encoding="utf-8"
    )
    (root / "research_control/ledger.jsonl").write_text(
        '{"event":"original"}\n', encoding="utf-8"
    )

    git(root, "add", ".")
    git(root, "commit", "-m", "baseline")

    return root


def make_registry(limit=90_000_000):
    return {
        "schema_version": 1,
        "registry_version": "test",
        "selection": {"mode": "tracked_changes_and_untracked_files"},
        "limits": {"max_file_size_bytes": limit},
        "archive": {
            "manifest_name": "_daily_research_manifest.json",
            "format": "tar.gz",
            "hash_algorithm": "sha256",
        },
        "artifacts": [
            {"id": "results", "path": "research_queue/results"},
            {"id": "ledger", "path": "research_control/ledger.jsonl"},
        ],
    }


def test_discovery_and_preservation():
    with tempfile.TemporaryDirectory() as temp:
        root = make_repo(temp)

        modified = root / "research_queue/results/modified.txt"
        deleted = root / "research_queue/results/deleted.txt"
        empty = root / "research_queue/results/empty.jsonl"
        new = root / "research_queue/results/new.jsonl"
        ignored = root / "research_queue/results/ignored.tmp"

        modified.write_text("changed content\n", encoding="utf-8")
        deleted.unlink()
        empty.write_bytes(b"")
        new.write_text('{"event":"new"}\n', encoding="utf-8")

        (root / ".gitignore").write_text(
            "research_queue/results/ignored.tmp\n", encoding="utf-8"
        )
        ignored.write_text("must not be archived\n", encoding="utf-8")

        original_bytes = {
            "modified": modified.read_bytes(),
            "empty": empty.read_bytes(),
            "new": new.read_bytes(),
            "ignored": ignored.read_bytes(),
        }

        registry = make_registry()
        discovery = archive_module.discover_changes(root, registry)

        statuses = {item["path"]: item["status"] for item in discovery["entries"]}
        assert statuses["research_queue/results/modified.txt"] == "M"
        assert statuses["research_queue/results/deleted.txt"] == "D"
        assert statuses["research_queue/results/empty.jsonl"] == "UNTRACKED"
        assert statuses["research_queue/results/new.jsonl"] == "UNTRACKED"
        assert "research_queue/results/ignored.tmp" in discovery["ignored_paths"]

        destination = Path(temp) / "output" / "research.tar.gz"
        result = archive_module.build_archive(
            root, registry, discovery, destination
        )

        assert destination.is_file()
        assert result["publish_safe"] is True
        assert result["ignored_path_count"] == 1

        records = {item["path"]: item for item in result["manifest"]["entries"]}
        assert records["research_queue/results/deleted.txt"]["status"] == "D"
        assert records["research_queue/results/deleted.txt"]["contents_included"] is False
        assert records["research_queue/results/empty.jsonl"]["size_bytes"] == 0
        assert records["research_queue/results/empty.jsonl"]["sha256"] == hashlib.sha256(b"").hexdigest()

        assert modified.read_bytes() == original_bytes["modified"]
        assert empty.read_bytes() == original_bytes["empty"]
        assert new.read_bytes() == original_bytes["new"]
        assert ignored.read_bytes() == original_bytes["ignored"]
        assert not deleted.exists()

        archive_module.verify_archive(destination, result["manifest"])


def test_oversized_file_is_preserved_but_flagged():
    with tempfile.TemporaryDirectory() as temp:
        root = make_repo(temp)
        large = root / "research_queue/results/large.bin"
        large.write_bytes(b"0123456789")

        registry = make_registry(limit=8)
        discovery = {
            "entries": [
                {"path": "research_queue/results/large.bin", "status": "UNTRACKED"}
            ],
            "ignored_paths": [],
        }

        destination = Path(temp) / "large.tar.gz"
        result = archive_module.build_archive(
            root, registry, discovery, destination
        )

        record = result["manifest"]["entries"][0]
        assert record["contents_included"] is True
        assert record["size_bytes"] == 10
        assert result["publish_safe"] is False
        assert destination.is_file()


def test_corrupt_archive_is_rejected():
    with tempfile.TemporaryDirectory() as temp:
        root = make_repo(temp)
        file_path = root / "research_queue/results/new.txt"
        file_path.write_text("archive me", encoding="utf-8")

        registry = make_registry()
        discovery = {
            "entries": [
                {"path": "research_queue/results/new.txt", "status": "UNTRACKED"}
            ],
            "ignored_paths": [],
        }

        destination = Path(temp) / "good.tar.gz"
        result = archive_module.build_archive(
            root, registry, discovery, destination
        )

        corrupted = Path(temp) / "corrupt.tar.gz"
        data = bytearray(destination.read_bytes())
        data[len(data) // 2] ^= 0xFF
        corrupted.write_bytes(data)

        try:
            archive_module.verify_archive(corrupted, result["manifest"])
        except Exception:
            pass
        else:
            raise AssertionError("Corrupt archive was accepted.")


def test_interrupted_packaging_leaves_no_archive():
    with tempfile.TemporaryDirectory() as temp:
        root = make_repo(temp)
        file_path = root / "research_queue/results/new.txt"
        file_path.write_text("preserve me", encoding="utf-8")

        registry = make_registry()
        discovery = {
            "entries": [
                {"path": "research_queue/results/new.txt", "status": "UNTRACKED"}
            ],
            "ignored_paths": [],
        }

        destination = Path(temp) / "interrupted.tar.gz"
        original_verifier = archive_module.verify_archive

        def injected_failure(*args, **kwargs):
            raise archive_module.ArchiveSafetyError("injected verification failure")

        archive_module.verify_archive = injected_failure
        try:
            try:
                archive_module.build_archive(
                    root, registry, discovery, destination
                )
            except archive_module.ArchiveSafetyError:
                pass
            else:
                raise AssertionError("Injected failure did not stop packaging.")
        finally:
            archive_module.verify_archive = original_verifier

        assert not destination.exists()
        assert file_path.read_text(encoding="utf-8") == "preserve me"
        assert list(Path(temp).glob("research-archive-*.tar.gz")) == []


def test_existing_destination_is_never_overwritten():
    with tempfile.TemporaryDirectory() as temp:
        root = make_repo(temp)
        destination = Path(temp) / "existing.tar.gz"
        destination.write_bytes(b"do not overwrite")

        try:
            archive_module.build_archive(
                root,
                make_registry(),
                {"entries": [], "ignored_paths": []},
                destination,
            )
        except archive_module.ArchiveSafetyError:
            pass
        else:
            raise AssertionError("Existing destination was overwritten.")

        assert destination.read_bytes() == b"do not overwrite"


def test_unsafe_paths_and_symlinks_are_rejected():
    with tempfile.TemporaryDirectory() as temp:
        root = make_repo(temp)
        outside = Path(temp) / "outside.txt"
        outside.write_text("outside repository", encoding="utf-8")

        try:
            archive_module.build_archive(
                root,
                make_registry(),
                {
                    "entries": [{"path": "../outside.txt", "status": "UNTRACKED"}],
                    "ignored_paths": [],
                },
                Path(temp) / "unsafe.tar.gz",
            )
        except archive_module.ArchiveSafetyError:
            pass
        else:
            raise AssertionError("Traversal path was accepted.")

        link = root / "research_queue/results/link.txt"
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            print("NOTE: Symlink creation unavailable on this platform.")
            return

        try:
            archive_module.build_archive(
                root,
                make_registry(),
                {
                    "entries": [
                        {"path": "research_queue/results/link.txt", "status": "UNTRACKED"}
                    ],
                    "ignored_paths": [],
                },
                Path(temp) / "symlink.tar.gz",
            )
        except archive_module.ArchiveSafetyError:
            pass
        else:
            raise AssertionError("Symlink candidate was accepted.")


def test_registry_rejects_path_traversal():
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "registry.json"
        registry = make_registry()
        registry["artifacts"][0]["path"] = "../outside"
        path.write_text(json.dumps(registry), encoding="utf-8")

        try:
            archive_module.load_registry(path)
        except archive_module.ArchiveSafetyError:
            pass
        else:
            raise AssertionError("Unsafe registry path was accepted.")



def test_registry_rejects_unsafe_manifest_names():
    with tempfile.TemporaryDirectory() as temp:
        unsafe_names = [
            "../outside.json",
            "/absolute.json",
            "research_queue//manifest.json",
        ]

        for number, name in enumerate(unsafe_names, start=1):
            registry = make_registry()
            registry["archive"]["manifest_name"] = name
            path = Path(temp) / f"unsafe-{number}.json"
            path.write_text(json.dumps(registry), encoding="utf-8")

            try:
                archive_module.load_registry(path)
            except archive_module.ArchiveSafetyError:
                pass
            else:
                raise AssertionError(
                    f"Unsafe manifest name was accepted: {name}"
                )


def test_registry_rejects_manifest_path_collision():
    with tempfile.TemporaryDirectory() as temp:
        colliding_names = [
            "research_queue/results",
            "research_queue/results/manifest.json",
            "research_queue",
        ]

        for number, name in enumerate(colliding_names, start=1):
            registry = make_registry()
            registry["archive"]["manifest_name"] = name
            path = Path(temp) / f"collision-{number}.json"
            path.write_text(json.dumps(registry), encoding="utf-8")

            try:
                archive_module.load_registry(path)
            except archive_module.ArchiveSafetyError:
                pass
            else:
                raise AssertionError(
                    f"Colliding manifest name was accepted: {name}"
                )

def main():
    tests = [
        test_discovery_and_preservation,
        test_oversized_file_is_preserved_but_flagged,
        test_corrupt_archive_is_rejected,
        test_interrupted_packaging_leaves_no_archive,
        test_existing_destination_is_never_overwritten,
        test_unsafe_paths_and_symlinks_are_rejected,
        test_registry_rejects_path_traversal,
        test_registry_rejects_unsafe_manifest_names,
        test_registry_rejects_manifest_path_collision,
        test_builder_rejects_unregistered_entries_and_ignored_paths,
    ]

    for test in tests:
        test()
        print(f"PASS: {test.__name__}")

    print(f"\nPASS: {len(tests)} archive regression tests.")




def test_builder_rejects_unregistered_entries_and_ignored_paths():
    with tempfile.TemporaryDirectory() as temp:
        root = make_repo(temp)

        outside = root / "tools/not-approved.txt"
        outside.parent.mkdir()
        outside.write_text("must not enter the research archive", encoding="utf-8")

        attempts = [
            {
                "entries": [
                    {"path": "tools/not-approved.txt", "status": "UNTRACKED"}
                ],
                "ignored_paths": [],
            },
            {
                "entries": [],
                "ignored_paths": ["tools/not-approved.txt"],
            },
        ]

        for number, discovery in enumerate(attempts, start=1):
            destination = Path(temp) / f"probe-{number}.tar.gz"

            try:
                archive_module.build_archive(
                    root,
                    make_registry(),
                    discovery,
                    destination,
                )
            except archive_module.ArchiveSafetyError:
                assert not destination.exists()
            else:
                raise AssertionError(
                    "Builder accepted an unregistered discovery path."
                )

if __name__ == "__main__":
    main()
