# File Management Program

The File Management Program is a local desktop application for browsing,
organizing, and recovering files and folders on your computer. It brings
common file actions, search, favourites, recent activity, and an
application-managed Trash into one interface. Your files stay in their normal
locations; SQLite stores application data such as preferences, favourites,
activity, and Trash records. The application does not require a web service or
cloud account.

## 01. Project Title & Description

The **File Management Program** is a Python desktop application built around
Tkinter. It addresses the need for a simple, searchable place to work with
local files while keeping file contents on the user's own computer. Its dark
sidebar, warm gold accents, file-type icons, and light/dark themes provide a
consistent visual style.

## 02. Project Screenshot

The screenshot below was captured from the running application using temporary
demonstration files and a temporary database. It does not show or alter the
user's personal files.

![File Management Program showing Home and recent items](assets/screenshot.png)

## 03. Features

- Browse local folders and files, and navigate with the sidebar, breadcrumbs,
  back/forward history, and parent-folder control.
- Home shows up to the three most recently opened folders, followed by
  recently opened files. Recent Files and Favourites have their own views.
- Search file and folder names recursively within the current directory.
- Filter and sort the current listing by supported file type, name, type, size,
  or modification date.
- Create files and folders; rename, copy, move, cut, and paste items.
- Open folders in the application and open files with the operating system's
  associated application.
- Move items into the application-managed Trash, restore them to their
  original locations, or permanently delete an individual trashed item after
  confirmation.
- View item name, type, extension, full path, size, and available timestamps.
- Mark and unmark favourites; review recent activity.
- Switch between list and grid views, choose a light or dark theme, and use
  file-type icons and image thumbnails.
- Use keyboard shortcuts for search, refresh, folder history, opening items,
  and moving selected items to Trash.
- Load directory listings and search results in the background so these
  operations do not block the interface while they run.

The application acts on the files and folders it finds on disk; it does not
use a hardcoded file listing or sample data at runtime.

## 04. Technologies Used

| Technology | Purpose |
| --- | --- |
| Python 3.10+ | Application logic and filesystem operations |
| Tkinter / ttk | Native desktop window and interface widgets |
| SQLite (`sqlite3`) | Local application data and activity history |
| Pillow | Background artwork, icons, and image thumbnails |
| `pathlib`, `shutil`, `os` | Paths and filesystem operations |
| `threading`, `queue` | Background directory and search work |

Pillow is the only third-party Python dependency listed in
[`requirements.txt`](requirements.txt). Tkinter and SQLite are part of the
Python standard distribution on most Windows installations. On Linux, install
the distribution's Tkinter package as needed (often named `python3-tk`).

## 05. Project Structure

```text
File-Management-Program/
├── assets/
│   ├── background.png          # Application background artwork
│   └── screenshot.png          # README screenshot
├── core/
│   ├── file_operations.py      # File validation, search, metadata, and actions
│   ├── file_types.py           # File type recognition and labels
│   └── trash_manager.py        # Application Trash filesystem operations
├── database/
│   └── db_manager.py           # SQLite schema and data access
├── ui/
│   ├── icon_provider.py        # File icons and image thumbnail cache
│   └── main_window.py          # Tkinter window, views, and event handlers
├── tests/                      # Focused automated test scripts
├── config.py                   # Project paths, theme, and path overrides
├── main.py                     # Application entry point
├── requirements.txt            # Python package dependencies
├── README.md
└── .gitignore
```

The SQLite database is created at runtime and is excluded from version
control. The local virtual environment (`.venv/`) is also ignored.

## 06. Installation & Setup

Use Python 3.10 or newer. Windows is the primary target; ensure Tkinter is
available in the Python installation.

In PowerShell, from the project directory:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py
```

If PowerShell activation is unavailable, run the environment's Python
directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

The default application database is `database/file_manager.db`. Managed Trash
items are stored in a per-user folder under the home directory, as defined in
`config.py`. Set either environment variable to customize those locations:

```powershell
$env:FILE_MANAGER_DATABASE_PATH = "D:\FileManagementData\file_manager.db"
$env:FILE_MANAGER_TRASH_PATH = "D:\FileManagementData\Trash"
python main.py
```

Absolute override paths are used as supplied. Relative override paths are
resolved from the project directory.

## 07. How to Use

### Navigate

- **Home** shows recently opened folders and files. Select an item and choose
  **Open Selected**, or double-click it.
- **All Files** opens the current folder browser. Use the sidebar categories
  and Quick Access entries to jump to common folders.
- **Recent Files** and **Favourites** show their corresponding saved items.
- **Trash** lists items moved into the application-managed Trash.
- Use the breadcrumb, back/forward buttons, and up-one-level button to move
  through folders. Refresh reloads the current view.
- The plus button beside Quick Access lets you add a folder shortcut.

### Find and organize

Type a filename or folder name in the search bar to search recursively under
the current directory. Use the file-type filter and sortable column headings
to narrow or reorder the current listing. Double-click a folder to navigate
into it; double-click a file to open it with its associated desktop
application.

Select an item before using file actions. **New** creates a file or folder.
Cut/copy followed by Paste moves or copies the selected item to the current
destination. Rename, Share (copies the item's path to the clipboard), Info,
Favourites, and Trash act on the selected item. On Home, Paste targets the
selected folder, or the parent folder of a selected file.

In Trash, select an item and choose **Restore Selected** to return it to its
original location. If that path is already occupied, restoration does not
overwrite it. **Delete Permanently** removes only the selected item and
requires confirmation.

Use the theme control to switch between light and dark appearance, and the
view controls to switch between list and grid layouts.

### Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl+F` | Focus the search field |
| `F5` | Refresh the current view |
| `Alt+Left` / `Alt+Right` | Navigate backward / forward |
| `Alt+Up` | Open the parent folder |
| `Enter` | Open the selected item |
| `Delete` | Move the selected item to Trash |

## 08. Database Design

The application initializes its SQLite tables when it opens the database.
Database records describe application state; file contents remain in the
filesystem.

| Table | Stored data |
| --- | --- |
| `favorites` | Unique item paths and the time they were favourited |
| `activity_logs` | Action name, item path, and activity timestamp |
| `preferences` | Unique setting names and their values, including the theme |
| `trash_items` | Original and Trash paths, item name/type, and deletion time |

Each table has an integer primary key. Unique constraints prevent duplicate
favourite paths, preference names, and Trash paths. The current schema does
not define foreign-key relationships between these tables.

Trash operations combine related database writes in SQLite transactions.
Filesystem changes cannot participate in a SQLite transaction, so the
application performs consistency checks and attempts a compensating restore
if saving or removing the corresponding Trash record fails.

## 09. Design Decisions

- **Local-first:** files are managed in place; the database keeps only
  application records and preferences.
- **Separate responsibilities:** `core/` contains filesystem and Trash rules,
  `database/` owns SQLite access, and `ui/` connects these features to Tkinter.
- **Collision-safe operations:** create, rename, copy, and move reject
  conflicting destination names rather than silently replacing existing
  items. Folder copy/move also prevents placing a folder inside itself.
- **Recoverable delete:** the normal Delete action moves an item to managed
  Trash. Permanent deletion is a separate, confirmed action available from
  Trash.
- **Responsive interface:** directory listing and search use background work;
  image thumbnail cache entries are released as views and folders change.
- **Standard-library foundations:** filesystem, threading, database, and UI
  functionality use Python's standard library wherever possible.

## 10. Testing

The `tests/` directory contains script-based tests for activity logging,
configuration and file types, database behavior, filesystem operations, icon
handling, search and metadata, sidebar styling, Trash, and UI views. Run all
test scripts from the project root in PowerShell:

```powershell
$env:PYTHONPATH = (Get-Location).Path
Get-ChildItem tests\test_*.py | ForEach-Object {
    & .\.venv\Scripts\python.exe $_.FullName
    if ($LASTEXITCODE -ne 0) { throw "Test failed: $($_.Name)" }
}
```

Filesystem and database tests use temporary directories and databases rather
than the application's persistent data. For a manual smoke test, launch the
app and check navigation, search, file actions, double-click opening, Trash
restore, theme switching, and refresh using disposable test files.

## 11. Error Handling & Security

- File and folder names are validated; path components, invalid Windows
  characters, and reserved Windows device names are rejected.
- Operations check that source and destination paths are usable and report
  filesystem or database errors through the interface and application log.
- SQLite queries use bound parameters. Database connections are closed after
  each operation.
- Trash paths use unique names. Restore refuses to overwrite an existing
  destination, and permanent deletion is restricted to an individual item
  directly inside the configured application Trash.
- The application has no HTTP API, authentication layer, or cloud transfer;
  it is a local desktop program. Users should still keep backups of important
  files. Permanently deleting an item from Trash cannot be undone by this
  application.

## 12. Future Improvements

Possible extensions include persistent, reorderable Quick Access shortcuts;
global search across selected locations; richer batch operations; additional
platform-specific integration and packaging; and expanded automated
cross-platform UI testing.

## 13. Author

**Author:** [Phumi-M]


