
from contextlib import closing
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch

from database.db_manager import DatabaseManager


def run_database_tests():
    with tempfile.TemporaryDirectory() as temporary_directory:
        database = DatabaseManager(
            Path(temporary_directory) / "test_file_manager.db"
        )

        print("PASS: Database initialised")

        with closing(database.get_connection()) as connection:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
            """)

            tables = {row["name"] for row in cursor.fetchall()}

            expected_tables = {
                "favorites",
                "activity_logs",
                "preferences",
                "trash_items",
            }

            assert expected_tables.issubset(tables), (
                f"Missing tables: {expected_tables - tables}"
            )

            print("PASS: Existing and Trash tables created")

        item_info = {
            "original_path": "C:/Documents/report.txt",
            "trash_path": "C:/AppTrash/unique_report.txt",
            "item_name": "report.txt",
            "item_type": "file",
            "trashed_at": "2026-12-16T12:00:00+00:00",
        }

        for invalid_metadata in (
            dict(item_info, item_type="shortcut"),
            dict(item_info, item_name="wrong-name.txt"),
        ):
            try:
                database.record_trash_item(invalid_metadata)
            except ValueError:
                continue
            raise AssertionError("Expected invalid Trash metadata to be rejected")
        assert database.get_trash_items() == []
        assert database.get_recent_activities() == []
        print("PASS: Invalid Trash metadata is rejected without partial records")

        legacy_metadata = dict(
            item_info,
            trash_path="C:/AppTrash/legacy_report.txt",
            trashed_at="2026-12-16T12:00:00",
        )
        database.add_trash_item(legacy_metadata)
        assert database.get_trash_items()[0]["trashed_at"] == (
            legacy_metadata["trashed_at"]
        )
        database.remove_trash_item(legacy_metadata["trash_path"])
        assert database.get_trash_items() == []
        print("PASS: Legacy timezone-naive Trash timestamps remain restorable")

        with patch.object(
            database,
            "_insert_activity",
            side_effect=sqlite3.OperationalError("simulated activity failure")
        ):
            try:
                database.record_trash_item(item_info)
            except sqlite3.OperationalError:
                pass
            else:
                raise AssertionError("Expected Trash transaction to fail")
        assert database.get_trash_items() == []
        assert database.get_recent_activities() == []
        print("PASS: Failed Trash activity insert rolls back its record")

        database.record_trash_item(item_info)
        trashed_items = database.get_trash_items()
        assert len(trashed_items) == 1
        assert trashed_items[0]["trash_path"] == item_info["trash_path"]
        assert trashed_items[0]["trashed_at"].endswith("+00:00")
        print("PASS: Trash record and activity stored atomically")

        try:
            database.record_trash_item(item_info)
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("Expected duplicate Trash path to be rejected")
        assert len(database.get_trash_items()) == 1
        assert len(database.get_recent_activities()) == 1
        print("PASS: Duplicate Trash records do not create duplicate activities")

        with patch.object(
            database,
            "_insert_activity",
            side_effect=sqlite3.OperationalError("simulated activity failure")
        ):
            try:
                database.record_restoration(
                    item_info["trash_path"],
                    item_info["original_path"]
                )
            except sqlite3.OperationalError:
                pass
            else:
                raise AssertionError("Expected restoration transaction to fail")
        assert len(database.get_trash_items()) == 1
        assert database.get_recent_activities()[0]["action"] == "TRASH"
        print("PASS: Failed restore activity insert rolls back record deletion")

        database.record_restoration(
            item_info["trash_path"],
            item_info["original_path"]
        )
        assert database.get_trash_items() == []
        activities = database.get_recent_activities()
        assert activities[0]["action"] == "RESTORE"
        assert activities[1]["action"] == "TRASH"
        print("PASS: Restore removes Trash record and records activity")
        assert database.get_recent_activities(0) == []
        try:
            database.get_recent_activities(-1)
        except ValueError:
            print("PASS: Invalid activity limits are rejected")
        else:
            raise AssertionError("Expected negative activity limit to fail")

        stats = database.get_dashboard_stats()
        assert stats["activities"] == 2
        assert stats["trashed_items"] == 0
        print("PASS: Dashboard statistics retrieved")

        assert database.get_preference("theme", "light") == "light"
        database.set_preference("theme", "dark")
        assert database.get_preference("theme") == "dark"
        database.set_preference("theme", "light")
        assert database.get_preference("theme") == "light"
        print("PASS: Preferences are persisted and updated")

        favorite_path = Path(temporary_directory) / "notes.txt"
        favorite_path.write_text("test", encoding="utf-8")
        assert database.add_favorite(favorite_path) is True
        assert database.add_favorite(favorite_path) is False
        assert database.is_favorite(favorite_path) is True
        assert database.get_favorites()[0]["path"] == str(favorite_path.resolve())
        try:
            database.add_favorite(Path(temporary_directory) / "missing.txt")
        except FileNotFoundError:
            print("PASS: Nonexistent favorite paths are rejected")
        else:
            raise AssertionError("Expected nonexistent favorite to be rejected")
        assert database.remove_favorite(favorite_path) is True
        assert database.is_favorite(favorite_path) is False
        print("PASS: Favorites can be added, listed, and removed")

    print("\nAll database tests passed successfully!")


if __name__ == "__main__":
    run_database_tests()
