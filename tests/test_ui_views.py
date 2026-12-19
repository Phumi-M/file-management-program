import os
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from core.file_operations import FileManager
from core.trash_manager import TrashManager
from database.db_manager import DatabaseManager
from ui.main_window import FileManagerWindow


def create_window_without_tk():
    window = object.__new__(FileManagerWindow)
    window.root = None
    window.current_view = None
    window.search_generation = 0
    window.view_container = Mock()
    existing_view = Mock()
    window.view_container.winfo_children.return_value = [existing_view]
    window.navigation_buttons = {
        "Overview": Mock(),
        "Home": Mock(),
        "My Files": Mock(),
        "Recent Files": Mock(),
        "Recent Activity": Mock(),
        "Trash": Mock(),
        "Favorites": Mock(),
    }
    window.create_overview_view = Mock()
    window.create_home_view = Mock()
    window.create_workspace = Mock()
    window.create_recent_activity_view = Mock()
    window.create_trash_view = Mock()
    window.create_favorites_view = Mock()
    return window, existing_view


def make_tree_selection(values):
    tree = Mock()
    tree.selection.return_value = ("selected",)
    tree.item.return_value = values
    return tree


def run_tests():
    startup_root = Mock()
    with (
        patch("ui.main_window.tk.Tk", return_value=startup_root),
        patch(
            "ui.main_window.FileManagerWindow",
            side_effect=sqlite3.OperationalError("database unavailable")
        ),
        patch("ui.main_window.messagebox.showerror") as show_startup_error,
    ):
        from ui.main_window import launch_application
        launch_application()
    show_startup_error.assert_called_once()
    startup_root.destroy.assert_called_once()
    startup_root.mainloop.assert_not_called()
    print("PASS: Database startup failures are reported without a traceback dialog")

    window, existing_view = create_window_without_tk()
    window.show_view("Trash")
    assert window.current_view == "Trash"
    existing_view.destroy.assert_called_once()
    window.create_trash_view.assert_called_once()
    window.navigation_buttons["Trash"].configure.assert_called_once()
    print("PASS: Navigation switches views and highlights the selected view")

    window, _ = create_window_without_tk()
    window.show_view("Favorites")
    assert window.current_view == "Favorites"
    window.create_favorites_view.assert_called_once()
    window.navigation_buttons["Favorites"].configure.assert_called_once()
    print("PASS: Favorites navigation opens and highlights its view")

    loading_window = object.__new__(FileManagerWindow)
    loading_window.current_directory = Path("C:/Downloads")
    loading_window.current_view = "My Files"
    loading_window.search_generation = 0
    loading_window.search_in_progress = False
    loading_window.active_search_query = "old query"
    loading_window.search_skipped = 1
    loading_window.search_error_message = "old error"
    loading_window.directory_load_error = True
    loading_window.directory_load_generation = 0
    loading_window.directory_load_in_progress = False
    loading_window.file_manager = Mock()
    loading_window.root = Mock()
    loading_window.directory_label = Mock()
    loading_window.search_status = Mock()
    loading_window.colors = {"accent": "#D6B878"}
    loading_window._set_application_status = Mock()
    loading_window._render_file_items = Mock()
    with patch("ui.main_window.threading.Thread") as thread_factory:
        loading_window.load_directory()
    loading_window.file_manager.list_directory.assert_not_called()
    thread_factory.assert_called_once()
    thread_factory.return_value.start.assert_called_once()
    assert loading_window.directory_load_in_progress is True
    print("PASS: Directory loading runs off the UI thread")

    theme_window = object.__new__(FileManagerWindow)
    theme_window.theme_name = "dark"
    theme_window.light_theme_button = Mock()
    theme_window.dark_theme_button = Mock()
    theme_window._update_theme_buttons()
    theme_window.light_theme_button.configure.assert_called_once_with(
        style="Dark.TButton"
    )
    theme_window.dark_theme_button.configure.assert_called_once_with(
        style="Accent.TButton"
    )
    theme_window.view_mode = "grid"
    theme_window.list_view_button = Mock()
    theme_window.grid_view_button = Mock()
    theme_window._update_file_view_buttons()
    theme_window.list_view_button.configure.assert_called_once_with(
        style="Dark.TButton"
    )
    theme_window.grid_view_button.configure.assert_called_once_with(
        style="Accent.TButton"
    )
    print("PASS: Theme and list/grid controls reflect their active states")

    responsive_window = object.__new__(FileManagerWindow)
    responsive_window.responsive_layout_job = None
    responsive_window.action_bar = Mock()
    responsive_window.action_bar.winfo_width.side_effect = [50, 1000]
    responsive_window.new_button = Mock()
    responsive_window.new_button.winfo_reqwidth.return_value = 10
    responsive_window.more_button = Mock()
    responsive_window.more_button.winfo_reqwidth.return_value = 10
    responsive_window.view_controls = Mock()
    responsive_window.view_controls.winfo_reqwidth.return_value = 10
    responsive_window.action_buttons = {"Cut": Mock(), "Copy": Mock()}
    for button in responsive_window.action_buttons.values():
        button.winfo_reqwidth.return_value = 10
    responsive_window.root = Mock()
    responsive_window.compact_toolbar = None
    responsive_window._apply_responsive_layout()
    assert responsive_window.compact_toolbar is True
    for button in responsive_window.action_buttons.values():
        button.pack_forget.assert_called_once()
    responsive_window._apply_responsive_layout()
    assert responsive_window.compact_toolbar is False
    for button in responsive_window.action_buttons.values():
        button.pack.assert_called_once_with(
            side="left",
            padx=2,
            before=responsive_window.more_button
        )
    print("PASS: Toolbar actions collapse and restore at responsive widths")

    resize_window = object.__new__(FileManagerWindow)
    resize_window.root = Mock()
    resize_window.container = Mock()
    resize_window.action_bar = Mock()
    resize_window.responsive_layout_job = None
    resize_window._responsive_layout_generation = 3
    resize_window._applying_responsive_layout = False
    resize_event = type("Event", (), {"widget": resize_window.root})()
    resize_window._schedule_responsive_layout(resize_event)
    first_resize_job = resize_window.responsive_layout_job
    resize_window._schedule_responsive_layout(resize_event)
    assert resize_window.root.after_idle.call_count == 1
    assert resize_window.responsive_layout_job == first_resize_job
    print("PASS: Repeated resize events coalesce into one layout callback")

    stale_toolbar = Mock()
    stale_toolbar.winfo_exists.return_value = False
    stale_window = object.__new__(FileManagerWindow)
    stale_window.current_view = "My Files"
    stale_window.back_button = stale_toolbar
    stale_window.forward_button = Mock()
    stale_window.up_button = Mock()
    stale_window.history_index = 1
    stale_window.directory_history = [Path("C:/"), Path("C:/Documents")]
    stale_window.current_directory = Path("C:/Documents")
    stale_window._update_directory_navigation_buttons()
    stale_toolbar.configure.assert_not_called()
    stale_window.forward_button.configure.assert_not_called()
    stale_window.up_button.configure.assert_not_called()
    print("PASS: Destroyed directory controls are never configured")

    lifecycle_window, _ = create_window_without_tk()
    lifecycle_window.root = Mock()
    lifecycle_window.current_view = "My Files"
    lifecycle_window.action_bar = Mock()
    lifecycle_window.back_button = Mock()
    lifecycle_window.forward_button = Mock()
    lifecycle_window.up_button = Mock()
    lifecycle_window.responsive_layout_job = "layout#1"
    lifecycle_window._responsive_layout_generation = 4
    old_toolbar = lifecycle_window.action_bar
    lifecycle_window.show_view("Trash")
    lifecycle_window.root.after_cancel.assert_called_once_with("layout#1")
    assert lifecycle_window.current_view == "Trash"
    assert lifecycle_window.action_bar is None
    assert lifecycle_window.back_button is None
    lifecycle_window._apply_responsive_layout(old_toolbar, 4)
    old_toolbar.winfo_width.assert_not_called()
    print("PASS: View teardown cancels and invalidates toolbar callbacks")

    navigation_state = object.__new__(FileManagerWindow)
    navigation_state.current_view = "My Files"
    navigation_state.back_button = Mock()
    navigation_state.forward_button = Mock()
    navigation_state.up_button = Mock()
    navigation_state.directory_history = [Path("C:/"), Path("C:/Documents")]
    navigation_state.history_index = 1
    navigation_state.current_directory = Path("C:/Documents")
    navigation_state._update_directory_navigation_buttons()
    navigation_state.back_button.configure.assert_called_with(state="normal")
    navigation_state.forward_button.configure.assert_called_with(
        state="disabled"
    )
    navigation_state.up_button.configure.assert_called_with(state="normal")
    print("PASS: Breadcrumb controls reflect available navigation history")

    sidebar_state = object.__new__(FileManagerWindow)
    sidebar_state.current_directory = Path("C:/Downloads")
    sidebar_state.sidebar_surface = "#211F1B"
    sidebar_state.sidebar_directory_hovered = None
    category_button = Mock()
    quick_access_button = Mock()
    sidebar_state.sidebar_directory_buttons = {
        category_button: Path("C:/Downloads"),
        quick_access_button: Path("C:/Desktop"),
    }
    sidebar_state._update_sidebar_directory_buttons()
    category_button.configure.assert_called_once_with(
        bg="#55421F",
        fg="#F1C55F"
    )
    quick_access_button.configure.assert_called_once_with(
        bg="#211F1B",
        fg="#E8E5DF"
    )
    print("PASS: Sidebar folder buttons highlight the current destination")

    empty_state_window = object.__new__(FileManagerWindow)
    empty_state_window.file_items = []
    empty_state_window.all_file_items = []
    empty_state_window.search_in_progress = True
    empty_state_window.search_error_message = ""
    empty_state_window.directory_load_error = False
    empty_state_window.active_search_query = "quarterly"
    empty_state_window.file_type_filter = "All types"
    empty_state_window.file_empty_state = Mock()
    empty_state_window._update_file_empty_state()
    empty_state_window.file_empty_state.configure.assert_called_once_with(
        text="Searching..."
    )
    print("PASS: Loading feedback is shown while search is in progress")

    window, _ = create_window_without_tk()
    window.show_view("Home")
    assert window.current_view == "Home"
    window.create_home_view.assert_called_once()
    window.navigation_buttons["Home"].configure.assert_called_once()
    window.show_view("All Files")
    assert window.current_view == "My Files"
    window.create_workspace.assert_called_once()
    print("PASS: Home and All Files navigate to distinct views")

    with tempfile.TemporaryDirectory() as temporary_directory:
        root = Path(temporary_directory)
        database = DatabaseManager(root / "test.db")
        trash_manager = TrashManager(root / "Trash")

        pdf_file = root / "report.pdf"
        pdf_file.write_bytes(b"pdf")
        text_file = root / "notes.txt"
        text_file.write_text("text", encoding="utf-8")
        folder = root / "folder"
        folder.mkdir()

        assert FileManagerWindow._filter_items_by_type(
            [pdf_file, text_file, folder],
            "PDF"
        ) == [pdf_file]
        assert FileManagerWindow._filter_items_by_type(
            [pdf_file, text_file, folder],
            "Folders"
        ) == [folder]
        print("PASS: File-type filtering selects matching files and folders")

        sort_window = object.__new__(FileManagerWindow)
        sort_window.file_type_filter = "All types"
        sort_window.view_mode = "list"
        sort_window._sort_reverse = {}
        sort_window.all_file_items = [text_file, folder, pdf_file]
        sort_window._populate_file_tree = Mock()
        sort_window._populate_grid = Mock()
        sort_window._update_directory_summary = Mock()
        os.utime(text_file, (100, 100))
        os.utime(pdf_file, (200, 200))
        sort_window.sort_file_tree("size")
        assert [item.name for item in sort_window.file_items] == [
            "folder", "report.pdf", "notes.txt"
        ]
        sort_window.sort_file_tree("name")
        assert [item.name for item in sort_window.file_items] == [
            "folder", "notes.txt", "report.pdf"
        ]
        sort_window.sort_file_tree("modified")
        assert [item.name for item in sort_window.file_items] == [
            "folder", "notes.txt", "report.pdf"
        ]
        print("PASS: Size and modification-date sorting use file metadata")

        property_window = object.__new__(FileManagerWindow)
        property_window.root = None
        property_window.get_selected_item = Mock(return_value=pdf_file)
        property_window.file_manager = FileManager()
        with patch("ui.main_window.messagebox.showinfo") as show_properties:
            property_window.show_file_information()
        property_text = show_properties.call_args[0][1]
        assert "Type: PDF Document" in property_text
        assert "Extension: .pdf" in property_text
        assert f"Full path: {pdf_file.resolve()}" in property_text
        print("PASS: Properties show type, extension, size, dates, and location")

        source = root / "report.txt"
        source.write_text("test data", encoding="utf-8")

        recent_file = root / "recent.txt"
        recent_file.write_text("recent", encoding="utf-8")
        recently_opened_folder = root / "recent-folder"
        recently_opened_folder.mkdir()
        home_database = DatabaseManager(root / "home.db")
        home_folders = []
        for name in ("home-old", "home-middle", "home-new", "home-newest"):
            directory = root / name
            directory.mkdir()
            home_folders.append(directory)
            home_database.log_activity("OPEN_FOLDER", directory)
        older_home_file = root / "home-older.txt"
        newer_home_file = root / "home-newer.txt"
        older_home_file.write_text("older", encoding="utf-8")
        newer_home_file.write_text("newer", encoding="utf-8")
        home_database.log_activity("OPEN_FILE", older_home_file)
        home_database.log_activity("OPEN_FILE", newer_home_file)
        home_database.log_activity("OPEN_FILE", older_home_file)
        database.log_activity("CREATE_FILE", recent_file)
        database.log_activity("OPEN_FOLDER", recently_opened_folder)
        database.log_activity("OPEN_FILE", recent_file)

        home_window = object.__new__(FileManagerWindow)
        home_window.database = home_database
        recent_folders, recent_home_files = home_window._get_home_recent_items()
        assert [path for path, _ in recent_folders] == [
            home_folders[3].resolve(),
            home_folders[2].resolve(),
            home_folders[1].resolve(),
        ]
        assert [path for path, _ in recent_home_files[:2]] == [
            older_home_file.resolve(),
            newer_home_file.resolve(),
        ]
        home_window.home_tree = make_tree_selection((
            "Folder",
            "2026-12-16 12:00:00",
            str(home_folders[3]),
        ))
        home_window.navigate_to_directory = Mock()
        home_window.open_file_item = Mock()
        home_window.open_home_selected_item()
        home_window.navigate_to_directory.assert_called_once_with(
            home_folders[3]
        )
        print("PASS: Home orders recent folders and files by actual activity")

        recent_window = object.__new__(FileManagerWindow)
        recent_window.database = database
        recent_window._create_item_list_view = Mock()
        recent_window.create_recent_files_view()
        recent_window._create_item_list_view.assert_called_once_with(
            "RECENT FILES",
            [recent_file],
            "No recently opened files.",
        )
        print("PASS: Recent Files contains opened files, not general activity")

        recent_window._show_operation_error = Mock()
        open_target = root / "opened.txt"
        open_target.write_text("open", encoding="utf-8")
        with patch("ui.main_window.os.startfile", create=True):
            recent_window.open_file_item(open_target)
        assert database.get_recent_activities()[0]["action"] == "OPEN_FILE"
        assert database.get_recent_activities()[0]["item_path"] == str(open_target)
        print("PASS: Successfully opened files are recorded as recent")

        failed_log_database = Mock()
        failed_log_database.log_activity.side_effect = sqlite3.OperationalError(
            "database unavailable"
        )
        paste_source = root / "paste-source.txt"
        paste_source.write_text("paste", encoding="utf-8")
        paste_destination = root / "paste-destination"
        paste_destination.mkdir()
        paste_window = object.__new__(FileManagerWindow)
        paste_window.root = None
        paste_window.file_manager = FileManager()
        paste_window.database = failed_log_database
        paste_window.clipboard_item = paste_source
        paste_window.clipboard_mode = "move"
        paste_window.current_directory = paste_destination
        paste_window.refresh_file_view = Mock()
        with (
            patch("ui.main_window.messagebox.showwarning") as showwarning,
            patch("ui.main_window.messagebox.showinfo"),
            patch("ui.main_window.messagebox.showerror") as showerror,
        ):
            paste_window.paste_clipboard_item()
        assert not paste_source.exists()
        assert (paste_destination / paste_source.name).read_text(
            encoding="utf-8"
        ) == "paste"
        assert paste_window.clipboard_item is None
        showwarning.assert_called_once()
        showerror.assert_not_called()
        print("PASS: Activity logging failure does not misreport a successful move")

        navigation_window = object.__new__(FileManagerWindow)
        navigation_window.current_view = "My Files"
        navigation_window.current_directory = root
        navigation_window.directory_history = [root]
        navigation_window.history_index = 0
        navigation_window.database = database
        navigation_window.load_directory = Mock()
        navigation_window._show_operation_error = Mock()
        navigation_window.navigate_to_directory(recently_opened_folder)
        assert database.get_recent_activities()[0]["action"] == "OPEN_FOLDER"
        assert database.get_recent_activities()[0]["item_path"] == str(
            recently_opened_folder.resolve()
        )
        print("PASS: Folder navigation records folder access")

        history_window = object.__new__(FileManagerWindow)
        history_window.current_view = "My Files"
        history_window.current_directory = recently_opened_folder
        history_window.directory_history = [root, recently_opened_folder]
        history_window.history_index = 1
        history_window.database = database
        history_window.load_directory = Mock()
        history_window.go_back()
        assert history_window.current_directory == root
        history_window.go_forward()
        assert history_window.current_directory == recently_opened_folder
        history_window.go_up()
        assert history_window.current_directory == root
        assert history_window.history_index == 2
        print("PASS: Back, forward, and up navigation update directory history")

        missing_history_window = object.__new__(FileManagerWindow)
        missing_history_window.root = None
        missing_history_window.current_view = "My Files"
        missing_history_window.current_directory = recently_opened_folder
        missing_history_window.directory_history = [
            root / "removed-folder",
            recently_opened_folder,
        ]
        missing_history_window.history_index = 1
        missing_history_window.database = database
        with patch("ui.main_window.messagebox.showerror"):
            missing_history_window.go_back()
        assert missing_history_window.current_directory == recently_opened_folder
        assert missing_history_window.history_index == 1
        print("PASS: Failed back navigation preserves the current history state")

        selection_window = object.__new__(FileManagerWindow)
        selection_window.root = None
        selection_window.file_tree = make_tree_selection((
            source.name,
            "Text Document",
            "9 B",
            "Dec 16, 2026  04:00 PM",
            "•••",
            str(source),
        ))
        assert selection_window.get_selected_item() == source
        print("PASS: File rows expose the correct path for toolbar actions")

        home_selection_window = object.__new__(FileManagerWindow)
        home_selection_window.current_view = "Home"
        home_selection_window.root = None
        home_selection_window.home_tree = make_tree_selection((
            source.name,
            "Text Document",
            str(source),
        ))
        assert home_selection_window.get_selected_item() == source
        assert home_selection_window._get_action_destination_directory() == root
        home_selection_window.home_tree.item.return_value = (
            folder.name,
            "Folder",
            str(folder),
        )
        assert (
            home_selection_window._get_action_destination_directory()
            == folder
        )
        print("PASS: Home toolbar actions use the selected recent item")

        double_click_window = object.__new__(FileManagerWindow)
        double_click_window.file_tree = make_tree_selection((
            pdf_file.name,
            "PDF Document",
            "3 B",
            "Dec 16, 2026  04:00 PM",
            "•••",
            str(pdf_file),
        ))
        double_click_window.file_tree.identify_row.return_value = str(pdf_file)
        double_click_window.open_file_item = Mock()
        double_click_window.navigate_into_folder(
            type("Event", (), {"x": 1, "y": 1})()
        )
        double_click_window.open_file_item.assert_called_once_with(pdf_file)
        print("PASS: Double-click opens files from the name or metadata cells")

        double_click_folder = root / "double-click-folder"
        double_click_folder.mkdir()
        folder_window = object.__new__(FileManagerWindow)
        folder_window.file_tree = make_tree_selection((
            double_click_folder.name,
            "Folder",
            "—",
            "Dec 16, 2026  04:00 PM",
            "•••",
            str(double_click_folder),
        ))
        folder_window.file_tree.identify_row.return_value = str(
            double_click_folder
        )
        folder_window.active_search_query = ""
        folder_window.navigate_to_directory = Mock()
        folder_window.navigate_into_folder(
            type("Event", (), {"x": 1, "y": 1})()
        )
        folder_window.navigate_to_directory.assert_called_once_with(
            double_click_folder
        )
        print("PASS: Double-click opens folders from the name column")

        window = object.__new__(FileManagerWindow)
        window.root = None
        window.current_view = "My Files"
        window.get_selected_item = Mock(return_value=source)
        window.trash_manager = trash_manager
        window.database = database
        window.load_directory = Mock()

        with (
            patch("ui.main_window.messagebox.askyesno", return_value=True),
            patch("ui.main_window.messagebox.showinfo"),
            patch("ui.main_window.messagebox.showerror"),
        ):
            window.trash_selected_item()

        assert not source.exists()
        trash_record = database.get_trash_items()[0]
        assert trash_record["item_name"] == "report.txt"
        assert database.get_recent_activities()[0]["action"] == "TRASH"
        print("PASS: Trash action moves the item and persists metadata")

        window.trash_tree = make_tree_selection((
            trash_record["item_name"],
            "File",
            trash_record["original_path"],
            trash_record["trashed_at"],
            trash_record["trash_path"],
        ))
        window.refresh_trash_view = Mock()
        with (
            patch("ui.main_window.messagebox.askyesno", return_value=True),
            patch("ui.main_window.messagebox.showinfo"),
            patch("ui.main_window.messagebox.showerror"),
        ):
            window.restore_selected_item()

        assert source.read_text(encoding="utf-8") == "test data"
        assert database.get_trash_items() == []
        assert database.get_recent_activities()[0]["action"] == "RESTORE"
        window.refresh_trash_view.assert_called_once()
        print("PASS: Restore removes its record only after restoring the item")

        permanent_source = root / "permanent.txt"
        permanent_source.write_text("remove", encoding="utf-8")
        permanent_info = trash_manager.trash_item(permanent_source)
        database.record_trash_item(permanent_info)
        window.trash_tree = make_tree_selection((
            permanent_info["item_name"],
            "File",
            permanent_info["original_path"],
            permanent_info["trashed_at"],
            permanent_info["trash_path"],
        ))
        with (
            patch("ui.main_window.messagebox.askyesno", return_value=False),
            patch("ui.main_window.messagebox.showinfo"),
        ):
            window.permanently_delete_selected_item()
        assert Path(permanent_info["trash_path"]).exists()
        assert len(database.get_trash_items()) == 1
        print("PASS: Cancelling permanent deletion preserves the item and record")

        with (
            patch.object(
                trash_manager,
                "permanently_delete_item",
                side_effect=PermissionError("file is in use")
            ),
            patch("ui.main_window.messagebox.askyesno", return_value=True),
            patch("ui.main_window.messagebox.showerror"),
        ):
            window.permanently_delete_selected_item()
        assert Path(permanent_info["trash_path"]).exists()
        assert len(database.get_trash_items()) == 1
        print("PASS: Failed permanent deletion restores its database record")

        with (
            patch.object(
                database,
                "remove_trash_item",
                side_effect=sqlite3.OperationalError("database unavailable")
            ),
            patch("ui.main_window.messagebox.askyesno", return_value=True),
            patch("ui.main_window.messagebox.showerror"),
        ):
            window.permanently_delete_selected_item()
        assert Path(permanent_info["trash_path"]).exists()
        assert len(database.get_trash_items()) == 1
        print("PASS: Database failure prevents permanent filesystem deletion")

        with (
            patch("ui.main_window.messagebox.askyesno", return_value=True),
            patch("ui.main_window.messagebox.showinfo"),
            patch("ui.main_window.messagebox.showwarning"),
        ):
            window.permanently_delete_selected_item()
        assert not Path(permanent_info["trash_path"]).exists()
        assert database.get_trash_items() == []
        assert database.get_recent_activities()[0]["action"] == "PERMANENT_DELETE"
        print("PASS: Confirmed permanent deletion removes item and Trash record")

        conflict_source = root / "conflict.txt"
        conflict_source.write_text("trashed content", encoding="utf-8")
        window.get_selected_item = Mock(return_value=conflict_source)
        with (
            patch("ui.main_window.messagebox.askyesno", return_value=True),
            patch("ui.main_window.messagebox.showinfo"),
            patch("ui.main_window.messagebox.showerror"),
        ):
            window.trash_selected_item()

        conflict_record = database.get_trash_items()[0]
        conflict_source.write_text("existing content", encoding="utf-8")
        window.trash_tree = make_tree_selection((
            conflict_record["item_name"],
            "File",
            conflict_record["original_path"],
            conflict_record["trashed_at"],
            conflict_record["trash_path"],
        ))
        with (
            patch("ui.main_window.messagebox.askyesno", return_value=True),
            patch("ui.main_window.messagebox.showerror"),
        ):
            window.restore_selected_item()

        assert conflict_source.read_text(encoding="utf-8") == "existing content"
        assert len(database.get_trash_items()) == 1
        assert Path(conflict_record["trash_path"]).exists()
        print("PASS: Restore conflict retains the Trash item and database record")

        conflict_source.unlink()
        with (
            patch.object(
                database,
                "record_restoration",
                side_effect=sqlite3.OperationalError("database unavailable")
            ),
            patch("ui.main_window.messagebox.askyesno", return_value=True),
            patch("ui.main_window.messagebox.showerror"),
        ):
            window.restore_selected_item()

        assert not conflict_source.exists()
        assert Path(conflict_record["trash_path"]).exists()
        assert len(database.get_trash_items()) == 1
        print("PASS: Database failure returns a restored item to Trash")

        failing_source = root / "database-failure.txt"
        failing_source.write_text("rollback me", encoding="utf-8")
        window.get_selected_item = Mock(return_value=failing_source)
        with (
            patch.object(
                database,
                "record_trash_item",
                side_effect=sqlite3.OperationalError("database unavailable")
            ),
            patch("ui.main_window.messagebox.askyesno", return_value=True),
            patch("ui.main_window.messagebox.showerror"),
        ):
            window.trash_selected_item()

        assert failing_source.read_text(encoding="utf-8") == "rollback me"
        remaining_items = database.get_trash_items()
        assert len(remaining_items) == 1
        assert remaining_items[0]["trash_path"] == conflict_record["trash_path"]
        print("PASS: Database failure rolls back the file move")

    print("\nAll UI view and Trash integration tests passed!")


if __name__ == "__main__":
    run_tests()
