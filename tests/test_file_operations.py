
import tempfile
from pathlib import Path
from unittest.mock import patch

from core.file_operations import FileManager, FileOperationError


def run_tests():
    manager = FileManager()

    with tempfile.TemporaryDirectory() as temporary_directory:
        base = Path(temporary_directory)

        # Test 1: Create a folder
        documents = manager.create_folder(base, "Documents")
        assert documents.exists()
        print("PASS: Create folder")

        # Test 2: Create a file
        notes = manager.create_file(documents, "notes.txt", "Hello World!")
        assert notes.exists()
        assert notes.read_text(encoding="utf-8") == "Hello World!"
        print("PASS: Create file")

        try:
            manager.create_file(documents, "notes.txt", "overwrite")
        except FileOperationError:
            pass
        else:
            raise AssertionError("Expected duplicate file creation to be rejected")
        assert notes.read_text(encoding="utf-8") == "Hello World!"
        print("PASS: File creation does not overwrite existing data")

        invalid_names = (
            "../escape.txt",
            r"..\escape.txt",
            "bad:name.txt",
            "CON",
            "trailing.",
        )
        for invalid_name in invalid_names:
            try:
                manager.create_file(documents, invalid_name)
            except FileOperationError:
                continue
            raise AssertionError(f"Expected invalid name rejection: {invalid_name}")
        assert not (base / "escape.txt").exists()
        print("PASS: Traversal and invalid Windows names are rejected")

        # Test 3: Rename a file
        renamed = manager.rename_item(notes, "my_notes.txt")
        assert renamed.name == "my_notes.txt"
        print("PASS: Rename file")

        # Test 4: Copy a file
        backup = manager.create_folder(base, "Backup")
        copied = manager.copy_item(renamed, backup)
        assert copied.exists()
        print("PASS: Copy file")

        copy_failure_source = manager.create_file(
            documents,
            "copy-failure.txt",
            "original"
        )

        def write_partial_copy(_source, destination, **_kwargs):
            Path(destination).write_text("partial", encoding="utf-8")
            raise OSError("simulated copy failure")

        try:
            with patch(
                "core.file_operations.shutil.copy2",
                side_effect=write_partial_copy
            ):
                manager.copy_item(copy_failure_source, backup)
        except OSError:
            pass
        else:
            raise AssertionError("Expected simulated copy failure")
        assert copy_failure_source.read_text(encoding="utf-8") == "original"
        assert not (backup / copy_failure_source.name).exists()
        assert not list(backup.glob(".file-manager-copy-*"))
        print("PASS: Failed copies leave no partial destination")

        copy_source = manager.create_folder(base, "CopySource")
        copy_destination = manager.create_folder(copy_source, "Destination")
        try:
            manager.copy_item(copy_source, copy_destination)
        except FileOperationError:
            print("PASS: Reject copying a folder into its subfolder")
        else:
            raise AssertionError("Expected nested folder copy to be rejected")

        folder_source = manager.create_folder(base, "FolderSource")
        (folder_source / "inside.txt").write_text("folder data", encoding="utf-8")
        copied_folder = manager.copy_item(folder_source, backup)
        assert (copied_folder / "inside.txt").read_text(
            encoding="utf-8"
        ) == "folder data"
        print("PASS: Copy folder and contents")

        # Test 5: Move files and folders
        archive = manager.create_folder(base, "Archive")
        moved = manager.move_item(copied, archive)
        assert moved.exists()
        assert not copied.exists()
        print("PASS: Move file")
        moved_folder = manager.move_item(copied_folder, archive)
        assert (moved_folder / "inside.txt").read_text(
            encoding="utf-8"
        ) == "folder data"
        assert not copied_folder.exists()
        print("PASS: Move folder and contents")

        # Test 6: List directory contents
        contents = manager.list_directory(archive)
        assert {item.name for item in contents} == {
            "my_notes.txt",
            "FolderSource",
        }
        print("PASS: List directory")

    print("\nAll file operation tests passed successfully!")


if __name__ == "__main__":
    run_tests()
