import tempfile
from pathlib import Path
from unittest.mock import patch

from core.file_operations import FileManager, FileOperationError


def inaccessible_walk(directory, onerror):
    _ = directory
    onerror(PermissionError("Access denied"))
    return iter(())


def run_tests():
    manager = FileManager()

    with tempfile.TemporaryDirectory() as temporary_directory:
        root = Path(temporary_directory)
        matching_folder = root / "Project Archive"
        matching_folder.mkdir()
        matching_file = matching_folder / "annual-report.txt"
        matching_file.write_text("report data", encoding="utf-8")
        (root / "unrelated.txt").write_text("other", encoding="utf-8")

        results, skipped = manager.search_items(root, "report")
        assert results == [matching_file]
        assert skipped == 0
        print("PASS: Search finds partial matches within the selected directory")

        folder_results, _ = manager.search_items(root, "archive")
        assert matching_folder in folder_results
        print("PASS: Search includes matching folders")

        file_info = manager.get_item_info(matching_file)
        assert file_info["name"] == "annual-report.txt"
        assert file_info["extension"] == ".txt"
        assert file_info["file_type"] == "Text Document"
        assert file_info["size_bytes"] == len("report data")
        assert file_info["size_incomplete"] is False
        print("PASS: File information includes type and size")

        folder_info = manager.get_item_info(matching_folder)
        assert folder_info["type"] == "Folder"
        assert folder_info["size_bytes"] == len("report data")
        print("PASS: Folder size is calculated")

        with patch("core.file_operations.os.walk", side_effect=inaccessible_walk):
            results, skipped = manager.search_items(root, "anything")
        assert results == []
        assert skipped == 1
        print("PASS: Search skips inaccessible directories")

        with patch("core.file_operations.os.walk", side_effect=inaccessible_walk):
            folder_info = manager.get_item_info(matching_folder)
        assert folder_info["size_incomplete"] is True
        print("PASS: Inaccessible folder content is reported as incomplete")

        try:
            manager.search_items(root / "missing", "item")
            raise AssertionError("Expected missing search directory to fail")
        except FileOperationError:
            print("PASS: Missing search directory is handled")

        try:
            manager.search_items(root, None)
            raise AssertionError("Expected invalid query to fail")
        except FileOperationError:
            print("PASS: Invalid search query is rejected")

        try:
            manager.get_item_info(root / "missing.txt")
            raise AssertionError("Expected missing item metadata to fail")
        except FileNotFoundError:
            print("PASS: Missing item metadata is handled")

    print("\nAll search and file information tests passed!")


if __name__ == "__main__":
    run_tests()
