
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import uuid

from config import get_trash_directory


class TrashManager:
    def __init__(self, trash_directory=None):
        if trash_directory is None:
            trash_directory = get_trash_directory()

        self.trash_directory = Path(
            os.path.abspath(Path(trash_directory).expanduser())
        )
        self.trash_directory.mkdir(parents=True, exist_ok=True)

    def trash_item(self, item_path):
        """Move a file or folder into the application Trash."""

        source = Path(os.path.abspath(Path(item_path).expanduser()))
        resolved_source = source.resolve()
        trash_directory = self.trash_directory.resolve()

        if not source.exists() and not source.is_symlink():
            raise FileNotFoundError("The selected item does not exist.")

        if resolved_source == trash_directory:
            raise ValueError("The Trash directory cannot be moved into itself.")

        if trash_directory in resolved_source.parents:
            raise ValueError("An item already in Trash cannot be trashed again.")

        if resolved_source in trash_directory.parents:
            raise ValueError(
                "A directory containing the application Trash cannot be trashed."
            )

        original_path = str(source)
        item_name = source.name
        item_type = "folder" if source.is_dir() else "file"

        while True:
            unique_name = f"{uuid.uuid4().hex}_{item_name}"
            destination = self.trash_directory / unique_name
            if not destination.exists() and not destination.is_symlink():
                break

        shutil.move(str(source), str(destination))

        return {
            "original_path": original_path,
            "trash_path": str(destination),
            "item_name": item_name,
            "item_type": item_type,
            "trashed_at": datetime.now(timezone.utc).isoformat(
                timespec="seconds"
            ),
        }

    def restore_item(self, trash_path, original_path):
        """Restore an item to its original location."""

        trashed_item = Path(os.path.abspath(Path(trash_path).expanduser()))
        original = Path(os.path.abspath(Path(original_path).expanduser()))
        trash_directory = self.trash_directory.resolve()

        if not trashed_item.exists() and not trashed_item.is_symlink():
            raise FileNotFoundError("The trashed item does not exist.")

        if trashed_item.parent.resolve() != trash_directory:
            raise ValueError("The selected item is not inside Trash.")

        if original.exists() or original.is_symlink():
            raise FileExistsError(
                "An item already exists at the original location."
            )

        original.parent.mkdir(parents=True, exist_ok=True)

        shutil.move(str(trashed_item), str(original))

        return str(original)

    def permanently_delete_item(self, trash_path):
        """Permanently remove one item located directly inside application Trash."""

        item = Path(os.path.abspath(Path(trash_path).expanduser()))
        trash_directory = self.trash_directory.resolve()

        if item.resolve() == trash_directory:
            raise ValueError("The application Trash directory cannot be deleted.")
        if item.parent.resolve() != trash_directory:
            raise ValueError(
                "Permanent deletion is limited to items in application Trash."
            )
        if not item.exists() and not item.is_symlink():
            raise FileNotFoundError("The selected trashed item does not exist.")

        if item.is_symlink() or not item.is_dir():
            item.unlink()
        else:
            shutil.rmtree(item)

    def return_to_trash(self, item_path, trash_path):
        """Move a restored item back to its original Trash location."""

        source = Path(os.path.abspath(Path(item_path).expanduser()))
        destination = Path(os.path.abspath(Path(trash_path).expanduser()))
        trash_directory = self.trash_directory.resolve()

        if not source.exists() and not source.is_symlink():
            raise FileNotFoundError("The restored item no longer exists.")

        if destination.parent.resolve() != trash_directory:
            raise ValueError("The destination is not inside application Trash.")

        if destination.exists() or destination.is_symlink():
            raise FileExistsError("The original Trash location is already occupied.")

        shutil.move(str(source), str(destination))
        return str(destination)
