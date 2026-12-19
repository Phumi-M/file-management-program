
import logging
import os
from pathlib import Path
import shutil
import tempfile

from core.file_types import get_file_type_label


logger = logging.getLogger(__name__)

_INVALID_NAME_CHARACTERS = set('<>:"|?*')
_RESERVED_WINDOWS_NAMES = {
    "CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}


class FileOperationError(Exception):
    """Raised when a file management operation cannot be completed."""
    pass


class FileManager:
    """Handles file and folder management operations."""

    @staticmethod
    def _validate_item_name(name, item_type):
        if not isinstance(name, str) or not name.strip():
            raise FileOperationError(f"Please provide a valid {item_type} name.")

        if (
            name in {".", ".."}
            or Path(name).name != name
            or "/" in name
            or "\\" in name
        ):
            raise FileOperationError(
                f"{item_type.title()} names cannot contain directory paths."
            )

        if (
            any(ord(character) < 32 or character in _INVALID_NAME_CHARACTERS
                for character in name)
            or name.endswith((".", " "))
        ):
            raise FileOperationError(f"The {item_type} name is not valid on Windows.")

        device_name = name.split(".", maxsplit=1)[0].upper()
        if (
            device_name in _RESERVED_WINDOWS_NAMES
            or device_name.rstrip(" .") in _RESERVED_WINDOWS_NAMES
        ):
            raise FileOperationError(
                f"'{name}' is a reserved Windows device name."
            )

    @staticmethod
    def _path_entry_exists(path):
        return path.exists() or path.is_symlink()

    def create_folder(self, parent_directory, folder_name):
        parent = Path(parent_directory)

        if not parent.is_dir():
            raise FileOperationError("The selected directory does not exist.")

        self._validate_item_name(folder_name, "folder")

        new_folder = parent / folder_name

        if self._path_entry_exists(new_folder):
            raise FileOperationError("A file or folder with this name already exists.")

        new_folder.mkdir()
        return new_folder

    def create_file(self, parent_directory, file_name, content=""):
        parent = Path(parent_directory)

        if not parent.is_dir():
            raise FileOperationError("The selected directory does not exist.")

        self._validate_item_name(file_name, "file")
        if not isinstance(content, str):
            raise FileOperationError("File content must be text.")

        new_file = parent / file_name

        if self._path_entry_exists(new_file):
            raise FileOperationError("A file or folder with this name already exists.")

        try:
            with new_file.open("x", encoding="utf-8") as file_handle:
                file_handle.write(content)
        except FileExistsError as error:
            raise FileOperationError(
                "A file or folder with this name already exists."
            ) from error
        return new_file

    def rename_item(self, source, new_name):
        source = Path(source)

        if not self._path_entry_exists(source):
            raise FileOperationError("The selected item does not exist.")

        self._validate_item_name(new_name, "new")

        destination = source.with_name(new_name)

        if self._path_entry_exists(destination):
            raise FileOperationError("An item with that name already exists.")

        return source.rename(destination)

    def copy_item(self, source, destination_directory):
        source = Path(source)
        destination_directory = Path(destination_directory)

        if not self._path_entry_exists(source):
            raise FileOperationError("The selected item does not exist.")

        if not destination_directory.is_dir():
            raise FileOperationError("The destination directory does not exist.")

        is_directory = source.is_dir() and not source.is_symlink()
        if is_directory:
            try:
                destination_directory.resolve().relative_to(source.resolve())
            except ValueError:
                pass
            else:
                raise FileOperationError(
                    "A folder cannot be copied into itself or one of its subfolders."
                )

        destination = destination_directory / source.name

        if self._path_entry_exists(destination):
            raise FileOperationError("An item with that name already exists at the destination.")

        with tempfile.TemporaryDirectory(
            prefix=".file-manager-copy-",
            dir=destination_directory
        ) as staging_directory:
            staged_item = Path(staging_directory) / source.name
            if is_directory:
                shutil.copytree(source, staged_item)
            else:
                shutil.copy2(
                    source,
                    staged_item,
                    follow_symlinks=not source.is_symlink()
                )
            os.rename(staged_item, destination)

        return destination

    def move_item(self, source, destination_directory):
        source = Path(source)
        destination_directory = Path(destination_directory)

        if not self._path_entry_exists(source):
            raise FileOperationError("The selected item does not exist.")

        if not destination_directory.is_dir():
            raise FileOperationError("The destination directory does not exist.")

        if source.is_dir() and not source.is_symlink():
            try:
                destination_directory.resolve().relative_to(source.resolve())
            except ValueError:
                pass
            else:
                raise FileOperationError(
                    "A folder cannot be moved into itself or one of its subfolders."
                )

        destination = destination_directory / source.name

        if self._path_entry_exists(destination):
            raise FileOperationError("An item with that name already exists at the destination.")

        return Path(shutil.move(str(source), str(destination)))

    def list_directory(self, directory):
        directory = Path(directory)

        if not directory.is_dir():
            raise FileOperationError("The selected directory does not exist.")

        return sorted(
            directory.iterdir(),
            key=lambda item: (not item.is_dir(), item.name.casefold())
        )

    def search_items(self, directory, query):
        directory = Path(directory)
        if not isinstance(query, str):
            raise FileOperationError("The search query must be text.")
        query = query.strip().casefold()

        if not directory.is_dir():
            raise FileOperationError(
                "The selected directory does not exist or cannot be accessed."
            )

        if not query:
            return [], 0

        skipped_directories = 0
        matching_items = []

        def handle_walk_error(_error):
            nonlocal skipped_directories
            skipped_directories += 1
            logger.warning("Skipping inaccessible search location: %s", _error)

        for current_directory, directories, files in os.walk(
            directory,
            onerror=handle_walk_error
        ):
            directories.sort(key=str.casefold)
            files.sort(key=str.casefold)

            for name in directories + files:
                if query in name.casefold():
                    matching_items.append(Path(current_directory) / name)

        matching_items.sort(
            key=lambda item: (
                not item.is_dir(),
                item.name.casefold(),
                str(item.parent).casefold()
            )
        )
        return matching_items, skipped_directories

    def get_item_info(self, item_path):
        item = Path(item_path).expanduser()
        item_stat = item.stat()
        is_directory = item.is_dir()
        size_bytes = item_stat.st_size
        size_incomplete = False

        if is_directory:
            size_bytes, size_incomplete = self._get_folder_size(item)

        created_at = getattr(item_stat, "st_birthtime", None)
        if created_at is None and os.name == "nt":
            created_at = getattr(item_stat, "st_ctime", None)

        return {
            "name": item.name or str(item),
            "path": str(item.resolve()),
            "type": "Folder" if is_directory else "File",
            "file_type": (
                "Folder" if is_directory else get_file_type_label(item)
            ),
            "extension": (
                "Folder" if is_directory else item.suffix or "No extension"
            ),
            "size_bytes": size_bytes,
            "size_incomplete": size_incomplete,
            "modified_at": item_stat.st_mtime,
            "created_at": created_at,
        }

    def _get_folder_size(self, directory):
        total_size = 0
        size_incomplete = False

        def handle_walk_error(_error):
            nonlocal size_incomplete
            size_incomplete = True
            logger.warning("Skipping inaccessible folder content: %s", _error)

        for current_directory, _, files in os.walk(
            directory,
            onerror=handle_walk_error
        ):
            for name in files:
                try:
                    total_size += (Path(current_directory) / name).lstat().st_size
                except OSError:
                    size_incomplete = True

        return total_size, size_incomplete
