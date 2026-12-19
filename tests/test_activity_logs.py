
import tempfile
from pathlib import Path

from database.db_manager import DatabaseManager


def run_activity_tests():
    with tempfile.TemporaryDirectory() as temporary_directory:
        database = DatabaseManager(
            Path(temporary_directory) / "test_file_manager.db"
        )

        database.log_activity(
            "CREATE_FOLDER",
            "C:/Test/Documents"
        )

        database.log_activity(
            "CREATE_FILE",
            "C:/Test/Documents/notes.txt"
        )

        activities = database.get_recent_activities()

        assert len(activities) == 2

        assert activities[0]["action"] == "CREATE_FILE"
        assert activities[1]["action"] == "CREATE_FOLDER"

        print("PASS: Activity recorded")
        print("PASS: Multiple activities recorded")
        print("PASS: Recent activities retrieved in order")

    print("\nAll activity log tests passed!")


if __name__ == "__main__":
    run_activity_tests()
