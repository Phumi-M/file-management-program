
from contextlib import closing
from datetime import datetime, timezone
import sqlite3
from pathlib import Path

from config import get_database_path


class DatabaseManager:
    """Manages the application's SQLite database."""

    def __init__(self, database_path=None):
        self.database_path = Path(
            database_path if database_path is not None else get_database_path()
        )
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

        self.initialize_database()

    def get_connection(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize_database(self):
        with closing(self.get_connection()) as connection, connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS favorites (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT NOT NULL UNIQUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS activity_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    action TEXT NOT NULL,
                    item_path TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS preferences (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    setting TEXT NOT NULL UNIQUE,
                    value TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS trash_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    original_path TEXT NOT NULL,
                    trash_path TEXT NOT NULL UNIQUE,
                    item_name TEXT NOT NULL,
                    item_type TEXT NOT NULL,
                    trashed_at TEXT NOT NULL
                )
            """)

    def close_connection(self, connection):
        connection.close()

    def log_activity(self, action, item_path):
        with closing(self.get_connection()) as connection, connection:
            self._insert_activity(connection, action, item_path)

    def get_recent_activities(self, limit=20):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError("Activity limit must be a non-negative integer.")

        with closing(self.get_connection()) as connection:
            cursor = connection.execute(
                """
                SELECT action, item_path, created_at
                FROM activity_logs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,)
            )

            return cursor.fetchall()

    def get_preference(self, setting, default=None):
        with closing(self.get_connection()) as connection:
            row = connection.execute(
                "SELECT value FROM preferences WHERE setting = ?",
                (setting,)
            ).fetchone()
            return row["value"] if row is not None else default

    def set_preference(self, setting, value):
        with closing(self.get_connection()) as connection, connection:
            connection.execute(
                """
                INSERT INTO preferences (setting, value)
                VALUES (?, ?)
                ON CONFLICT(setting) DO UPDATE SET value = excluded.value
                """,
                (setting, str(value))
            )

    def add_trash_item(self, item_info):
        with closing(self.get_connection()) as connection, connection:
            self._insert_trash_item(connection, item_info)

    def record_trash_item(self, item_info):
        with closing(self.get_connection()) as connection, connection:
            self._insert_trash_item(connection, item_info)
            self._insert_activity(
                connection,
                "TRASH",
                item_info["original_path"]
            )

    def get_trash_items(self):
        with closing(self.get_connection()) as connection:
            return connection.execute(
                """
                SELECT * FROM trash_items
                ORDER BY id DESC
                """
            ).fetchall()

    def remove_trash_item(self, trash_path):
        with closing(self.get_connection()) as connection, connection:
            row = connection.execute(
                "SELECT * FROM trash_items WHERE trash_path = ?",
                (str(trash_path),)
            ).fetchone()
            if row is None:
                raise ValueError("The selected Trash record no longer exists.")

            cursor = connection.execute(
                "DELETE FROM trash_items WHERE id = ?",
                (row["id"],)
            )
            if cursor.rowcount != 1:
                raise ValueError("The selected Trash record could not be removed.")
            return dict(row)

    def record_restoration(self, trash_path, original_path):
        with closing(self.get_connection()) as connection, connection:
            cursor = connection.execute(
                "DELETE FROM trash_items WHERE trash_path = ?",
                (str(trash_path),)
            )

            if cursor.rowcount != 1:
                raise ValueError("The selected Trash record no longer exists.")

            self._insert_activity(
                connection,
                "RESTORE",
                original_path
            )

    def get_dashboard_stats(self):
        with closing(self.get_connection()) as connection:
            row = connection.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM favorites) AS favorites,
                    (SELECT COUNT(*) FROM activity_logs) AS activities,
                    (SELECT COUNT(*) FROM trash_items) AS trashed_items
                """
            ).fetchone()
            return dict(row)

    def add_favorite(self, item_path):
        path = Path(item_path).expanduser()
        if not path.exists() and not path.is_symlink():
            raise FileNotFoundError("Cannot favourite an item that no longer exists.")

        with closing(self.get_connection()) as connection, connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO favorites (path) VALUES (?)",
                (str(path.resolve()),)
            )
            return cursor.rowcount == 1

    def remove_favorite(self, item_path):
        with closing(self.get_connection()) as connection, connection:
            cursor = connection.execute(
                "DELETE FROM favorites WHERE path = ?",
                (str(Path(item_path).resolve()),)
            )
            return cursor.rowcount == 1

    def get_favorites(self):
        with closing(self.get_connection()) as connection:
            return connection.execute(
                """
                SELECT path, created_at
                FROM favorites
                ORDER BY id DESC
                """
            ).fetchall()

    def is_favorite(self, item_path):
        with closing(self.get_connection()) as connection:
            row = connection.execute(
                "SELECT 1 FROM favorites WHERE path = ?",
                (str(Path(item_path).resolve()),)
            ).fetchone()
            return row is not None

    @staticmethod
    def _insert_trash_item(connection, item_info):
        try:
            original_path = item_info["original_path"]
            trash_path = item_info["trash_path"]
            item_name = item_info["item_name"]
            item_type = item_info["item_type"]
            trashed_at = item_info["trashed_at"]
        except (KeyError, TypeError) as error:
            raise ValueError("Trash metadata is incomplete.") from error

        if (
            not isinstance(original_path, str)
            or not isinstance(trash_path, str)
            or not isinstance(item_name, str)
            or not isinstance(item_type, str)
            or not isinstance(trashed_at, str)
            or not original_path
            or not trash_path
            or not item_name
            or Path(original_path).name != item_name
            or item_type not in {"file", "folder"}
        ):
            raise ValueError("Trash metadata is invalid.")

        try:
            timestamp = datetime.fromisoformat(trashed_at)
        except (TypeError, ValueError) as error:
            raise ValueError("Trash timestamp must be ISO 8601.") from error
        normalized_timestamp = (
            timestamp.astimezone(timezone.utc).isoformat(timespec="seconds")
            if timestamp.utcoffset() is not None
            else trashed_at
        )
        connection.execute(
            """
            INSERT INTO trash_items (
                original_path,
                trash_path,
                item_name,
                item_type,
                trashed_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                original_path,
                trash_path,
                item_name,
                item_type,
                normalized_timestamp,
            ),
        )

    @staticmethod
    def _insert_activity(connection, action, item_path):
        connection.execute(
            """
            INSERT INTO activity_logs (action, item_path)
            VALUES (?, ?)
            """,
            (action, str(item_path))
        )
