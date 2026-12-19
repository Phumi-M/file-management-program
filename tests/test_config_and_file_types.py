import os
from pathlib import Path
from unittest.mock import patch

from config import PROJECT_ROOT, get_database_path, get_trash_directory
from core.file_types import get_file_kind, get_file_type_label


def run_tests():
    assert get_database_path() == (
        PROJECT_ROOT / "database" / "file_manager.db"
    ).resolve()
    assert get_trash_directory() == (
        Path.home() / "ObsidianFileManager" / "Trash"
    ).resolve()
    print("PASS: Default paths are independent of the launch directory")

    with patch.dict(os.environ, {
        "FILE_MANAGER_DATABASE_PATH": "state/custom.db",
        "FILE_MANAGER_TRASH_PATH": "state/custom-trash",
    }):
        assert get_database_path() == (
            PROJECT_ROOT / "state" / "custom.db"
        ).resolve()
        assert get_trash_directory() == (
            PROJECT_ROOT / "state" / "custom-trash"
        ).resolve()
    print("PASS: Relative path overrides resolve from the project root")

    assert get_file_kind(Path("proposal.DOCM")) == "word"
    assert get_file_type_label(Path("proposal.DOCM")) == "Word Document"
    assert get_file_kind(Path("budget.xlsx")) == "excel"
    assert get_file_type_label(Path("photo.jpeg")) == "JPEG Image"
    assert get_file_type_label(Path("notes.md")) == "Markdown Document"
    assert get_file_type_label(Path("unknown")) == "File"
    print("PASS: File icons and display labels share extension categories")

    print("\nAll configuration and file type tests passed!")


if __name__ == "__main__":
    run_tests()
