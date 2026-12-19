
from datetime import datetime, timedelta
import tempfile
from pathlib import Path

from core.trash_manager import TrashManager


def run_tests():
    with tempfile.TemporaryDirectory() as temporary_directory:
        base = Path(temporary_directory)
        trash_directory = base / "Trash"

        manager = TrashManager(trash_directory)

        # Test 1: Trash a file
        file_path = base / "test.txt"
        file_path.write_text("Hello Obsidian!")

        file_info = manager.trash_item(file_path)

        assert not file_path.exists()
        assert Path(file_info["trash_path"]).exists()
        assert file_info["original_path"] == str(file_path.resolve())
        timestamp = datetime.fromisoformat(file_info["trashed_at"])
        assert timestamp.utcoffset() == timedelta(0)
        print("PASS: File moved into Trash")
        print("PASS: Trash timestamp includes an explicit UTC offset")

        first_parent = base / "first"
        second_parent = base / "second"
        first_parent.mkdir()
        second_parent.mkdir()
        first_copy = first_parent / "duplicate.txt"
        second_copy = second_parent / "duplicate.txt"
        first_copy.write_text("first")
        second_copy.write_text("second")
        first_info = manager.trash_item(first_copy)
        second_info = manager.trash_item(second_copy)
        assert first_info["trash_path"] != second_info["trash_path"]
        print("PASS: Same-named items receive unique Trash paths")

        try:
            manager.trash_item(trash_directory)
            raise AssertionError("Expected Trash directory protection")
        except ValueError:
            print("PASS: Trash directory cannot be moved into Trash")

        try:
            manager.trash_item(base)
            raise AssertionError("Expected containing directory protection")
        except ValueError:
            print("PASS: Directory containing Trash cannot be moved")

        # Test 2: Trash a folder
        folder_path = base / "TestFolder"
        folder_path.mkdir()
        (folder_path / "inside.txt").write_text("Folder content")

        folder_info = manager.trash_item(folder_path)

        assert not folder_path.exists()
        assert Path(folder_info["trash_path"]).exists()
        print("PASS: Folder moved into Trash")

        restored_folder = manager.restore_item(
            folder_info["trash_path"],
            folder_info["original_path"],
        )
        assert (Path(restored_folder) / "inside.txt").read_text() == (
            "Folder content"
        )
        print("PASS: Folder restored successfully")

        # Test 3: Restore a file
        restored_path = manager.restore_item(
            file_info["trash_path"],
            file_info["original_path"],
        )

        assert Path(restored_path).exists()
        assert Path(restored_path).read_text() == "Hello Obsidian!"
        print("PASS: File restored successfully")

        permanent_file = trash_directory / "permanent-file.txt"
        permanent_file.write_text("remove me", encoding="utf-8")
        manager.permanently_delete_item(permanent_file)
        assert not permanent_file.exists()

        permanent_folder = trash_directory / "permanent-folder"
        permanent_folder.mkdir()
        (permanent_folder / "inside.txt").write_text("remove me")
        manager.permanently_delete_item(permanent_folder)
        assert not permanent_folder.exists()
        print("PASS: Permanent deletion removes files and folders in Trash")

        protected_file = base / "outside-trash.txt"
        protected_file.write_text("preserve", encoding="utf-8")
        for protected_path in (trash_directory, protected_file):
            try:
                manager.permanently_delete_item(protected_path)
            except ValueError:
                continue
            raise AssertionError("Expected deletion outside a Trash item to fail")
        assert trash_directory.is_dir()
        assert protected_file.read_text(encoding="utf-8") == "preserve"
        print("PASS: Permanent deletion cannot remove Trash or external items")

        symlink_target = base / "symlink-target.txt"
        symlink_target.write_text("target data")
        symlink_path = base / "symlink.txt"
        try:
            symlink_path.symlink_to(symlink_target)
        except (OSError, NotImplementedError):
            print("SKIP: Symlink safety test (symlinks unavailable)")
        else:
            symlink_info = manager.trash_item(symlink_path)
            trashed_symlink = Path(symlink_info["trash_path"])
            assert symlink_target.read_text() == "target data"
            assert trashed_symlink.is_symlink()
            restored_symlink = Path(manager.restore_item(
                trashed_symlink,
                symlink_info["original_path"],
            ))
            assert restored_symlink.is_symlink()
            assert symlink_target.read_text() == "target data"
            print("PASS: Trashing and restoring a symlink preserves its target")

        # Test 4: Prevent overwriting
        existing_file = base / "existing.txt"
        existing_file.write_text("Original content")

        another_file = base / "another.txt"
        another_file.write_text("New content")

        another_info = manager.trash_item(another_file)

        try:
            manager.restore_item(
                another_info["trash_path"],
                str(existing_file),
            )
            raise AssertionError("Expected FileExistsError")
        except FileExistsError:
            print("PASS: Existing files are protected")

        # Test 5: Restore recreates missing original directories
        nested_directory = base / "removed" / "nested"
        nested_directory.mkdir(parents=True)
        nested_file = nested_directory / "restored.txt"
        nested_file.write_text("Restore content")
        nested_info = manager.trash_item(nested_file)
        nested_directory.rmdir()
        (base / "removed").rmdir()

        restored_nested = manager.restore_item(
            nested_info["trash_path"],
            nested_info["original_path"],
        )
        assert Path(restored_nested).read_text() == "Restore content"
        print("PASS: Missing original directories are recreated")

    print("\nAll Trash Manager tests passed!")


if __name__ == "__main__":
    run_tests()
