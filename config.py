import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_THEME = "light"


def _configured_path(environment_variable, default):
    value = os.environ.get(environment_variable)
    path = Path(value).expanduser() if value else Path(default)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


def get_database_path():
    return _configured_path(
        "FILE_MANAGER_DATABASE_PATH",
        PROJECT_ROOT / "database" / "file_manager.db"
    )


def get_trash_directory():
    return _configured_path(
        "FILE_MANAGER_TRASH_PATH",
        Path.home() / "ObsidianFileManager" / "Trash"
    )