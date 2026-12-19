
import logging
import os
import queue
import sqlite3
import threading
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from pathlib import Path
import webbrowser
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageTk

from config import DEFAULT_THEME
from core.file_operations import FileManager, FileOperationError
from core.file_types import get_file_kind, get_file_type_label
from core.trash_manager import TrashManager
from database.db_manager import DatabaseManager
from ui.icon_provider import IconProvider


logger = logging.getLogger(__name__)

_FILE_TYPE_FILTERS = {
    "PDF": "pdf",
    "Word": "word",
    "Spreadsheets": "excel",
    "Presentations": "powerpoint",
    "Images": "image",
    "Text": "text",
    "Audio": "audio",
    "Video": "video",
    "Archives": "archive",
    "Other files": "file",
}


class FileManagerWindow:

    def __init__(self, root):
        self.root = root
        self.icon_provider = IconProvider(root)
        self.file_manager = FileManager()
        self.database = DatabaseManager()
        self.trash_manager = TrashManager()
        self.current_directory = Path.home()
        self.directory_history = [self.current_directory.resolve()]
        self.history_index = 0
        self.current_view = None
        self.active_navigation = None
        self.sidebar_hovered = None
        self.navigation_buttons = {}
        self.category_buttons = {}
        self.sidebar_directory_buttons = {}
        self.quick_access_directory_buttons = {}
        self.sidebar_directory_hovered = None
        self.sidebar_surface = "#211F1B"
        preferred_theme = self.database.get_preference(
            "theme",
            DEFAULT_THEME
        )
        self.theme_name = (
            preferred_theme if preferred_theme in {"light", "dark"}
            else DEFAULT_THEME
        )
        self.colors = self._get_theme_colors()
        self.clipboard_item = None
        self.clipboard_mode = None
        self.file_items = []
        self.all_file_items = []
        self.selected_item_path = None
        self.file_type_filter = "All types"
        self._sort_reverse = {}
        self.view_mode = "list"
        self.quick_access_paths = [
            ("Desktop", Path.home() / "Desktop"),
            ("Documents", Path.home() / "Documents"),
            ("Downloads", Path.home() / "Downloads"),
        ]
        self.search_generation = 0
        self.search_results = queue.Queue()
        self.search_in_progress = False
        self.active_search_query = ""
        self.search_skipped = 0
        self.search_error_message = ""
        self.directory_load_error = False
        self.directory_load_generation = 0
        self.directory_load_results = queue.Queue()
        self.directory_load_in_progress = False
        self.file_render_generation = 0
        self.file_render_job = None
        self.file_render_in_progress = False
        self.summary_generation = 0
        self.summary_results = queue.Queue()
        self.background_resize_job = None
        self.responsive_layout_job = None
        self._responsive_layout_generation = 0
        self._applying_responsive_layout = False
        self.compact_toolbar = None
        self.action_bar = None
        self.back_button = None
        self.forward_button = None
        self.up_button = None

        self.root.title("File Manager")
        self.root.geometry("1360x820")
        self.root.minsize(900, 600)
        self.root.configure(bg="#111111")

        self.base_directory = Path(__file__).resolve().parent.parent
        self.background_path = self.base_directory / "assets" / "background.png"

        self.setup_styles()
        self.create_background()
        self.create_layout()
        self.root.bind(
            "<Configure>",
            self._schedule_responsive_layout,
            add="+"
        )
        self.root.bind("<Control-f>", self._focus_search, add="+")
        self.root.bind("<F5>", self._refresh_current_view, add="+")
        self.root.bind("<Alt-Left>", self._go_back_shortcut, add="+")
        self.root.bind("<Alt-Right>", self._go_forward_shortcut, add="+")
        self.root.bind("<Alt-Up>", self._go_up_shortcut, add="+")
        self.show_view("Home")
        self.root.after(100, self._poll_search_results)
        self.root.after(75, self._poll_directory_load_results)

    def _get_theme_colors(self):
        if self.theme_name == "dark":
            return {
                "main": "#17191C",
                "panel": "#1E2125",
                "surface": "#272A2F",
                "input": "#292C31",
                "text": "#F2F0EA",
                "muted": "#A0A1A3",
                "border": "#383B40",
                "accent": "#D6B878",
                "accent_text": "#151515",
                "selected": "#493D29",
            }
        return {
            "main": "#F4F4F2",
            "panel": "#FFFFFF",
            "surface": "#F0F1F1",
            "input": "#ECEDEE",
            "text": "#191A1D",
            "muted": "#777A7D",
            "border": "#E0E1E0",
            "accent": "#D99D27",
            "accent_text": "#191919",
            "selected": "#FFF0CE",
        }

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        colors = self.colors

        style.configure(
            "Treeview",
            background=colors["panel"],
            foreground=colors["text"],
            fieldbackground=colors["panel"],
            rowheight=42,
            borderwidth=0,
            font=("Segoe UI", 10)
        )

        style.configure(
            "Treeview.Heading",
            background=colors["surface"],
            foreground=colors["muted"],
            font=("Segoe UI", 10, "bold"),
            borderwidth=1,
            bordercolor=colors["border"],
            relief="raised"
        )
        style.map(
            "Treeview.Heading",
            background=[("active", colors["surface"])],
            relief=[("pressed", "sunken"), ("active", "raised")]
        )
        style.configure(
            "Dark.TButton",
            background=colors["surface"],
            foreground=colors["text"],
            padding=(10, 7),
            borderwidth=1,
            bordercolor=colors["border"],
            lightcolor=colors["panel"],
            darkcolor=colors["border"],
            relief="raised"
        )
        style.map(
            "Dark.TButton",
            background=[
                ("active", colors["border"]),
                ("disabled", colors["surface"])
            ],
            foreground=[("disabled", colors["muted"])],
            bordercolor=[("active", colors["accent"])],
            relief=[("pressed", "sunken"), ("active", "raised")]
        )
        style.configure(
            "Accent.TButton",
            background=colors["accent"],
            foreground=colors["accent_text"],
            padding=(11, 7),
            borderwidth=1,
            bordercolor="#A87924",
            lightcolor="#F2D28D",
            darkcolor="#A87924",
            relief="raised"
        )
        style.map(
            "Accent.TButton",
            background=[
                ("active", "#E6B64F"),
                ("pressed", "#BA8120"),
                ("disabled", colors["border"])
            ],
            foreground=[("disabled", colors["muted"])],
            bordercolor=[("active", "#F1CE7A")],
            relief=[("pressed", "sunken"), ("active", "raised")]
        )
        style.map(
            "Treeview",
            background=[("selected", colors["selected"])],
            foreground=[("selected", colors["text"])]
        )

    def create_background(self):
        self.background_label = tk.Label(self.root, bg="#111111")
        self.background_label.place(x=0, y=0, relwidth=1, relheight=1)

        if not self.background_path.exists():
            return

        try:
            self.background_source = Image.open(self.background_path).convert("RGB")
        except OSError:
            logger.exception("Could not load background image: %s", self.background_path)
            return

        self.root.bind("<Configure>", self._schedule_background_resize, add="+")
        self._resize_background()

    def _schedule_background_resize(self, _event):
        if _event.widget is not self.root:
            return
        if self.background_resize_job is not None:
            self.root.after_cancel(self.background_resize_job)
        self.background_resize_job = self.root.after(
            100,
            self._resize_background
        )

    def _schedule_responsive_layout(self, event):
        if self._applying_responsive_layout:
            return
        if event.widget not in (
            self.root,
            self.container,
            getattr(self, "action_bar", None),
        ):
            return
        self._queue_responsive_layout()

    @staticmethod
    def _widget_exists(widget):
        return widget is not None and bool(widget.winfo_exists())

    def _queue_responsive_layout(self, delay=None):
        toolbar = getattr(self, "action_bar", None)
        if (
            getattr(self, "responsive_layout_job", None) is not None
            or getattr(self, "root", None) is None
            or not self._widget_exists(toolbar)
        ):
            return
        generation = getattr(self, "_responsive_layout_generation", 0)
        if delay is None:
            self.responsive_layout_job = self.root.after_idle(
                self._apply_responsive_layout,
                toolbar,
                generation
            )
        else:
            self.responsive_layout_job = self.root.after(
                delay,
                self._apply_responsive_layout,
                toolbar,
                generation
            )

    def _cancel_responsive_layout(self):
        self._responsive_layout_generation = (
            getattr(self, "_responsive_layout_generation", 0) + 1
        )
        pending_job = getattr(self, "responsive_layout_job", None)
        self.responsive_layout_job = None
        if pending_job is not None and getattr(self, "root", None) is not None:
            self.root.after_cancel(pending_job)

    def _apply_responsive_layout(self, toolbar=None, generation=None):
        if toolbar is None:
            toolbar = getattr(self, "action_bar", None)
        if generation is None:
            generation = getattr(self, "_responsive_layout_generation", 0)
        if (
            generation != getattr(self, "_responsive_layout_generation", 0)
            or toolbar is not getattr(self, "action_bar", None)
        ):
            return
        self.responsive_layout_job = None
        if not self._widget_exists(toolbar):
            return
        if (
            not self._widget_exists(getattr(self, "new_button", None))
            or not self._widget_exists(getattr(self, "more_button", None))
        ):
            return

        available_width = toolbar.winfo_width()
        if available_width <= 1:
            self._queue_responsive_layout(delay=100)
            return

        self.more_button.configure(text="•••", width=3)
        self._applying_responsive_layout = True
        try:
            self.root.update_idletasks()
        finally:
            self._applying_responsive_layout = False
        if (
            generation != getattr(self, "_responsive_layout_generation", 0)
            or toolbar is not getattr(self, "action_bar", None)
            or not self._widget_exists(toolbar)
        ):
            return
        required_width = (
            self.new_button.winfo_reqwidth()
            + self.more_button.winfo_reqwidth()
            + (
                self.view_controls.winfo_reqwidth()
                if self.view_controls is not None
                else 0
            )
            + sum(button.winfo_reqwidth() for button in self.action_buttons.values())
            + 8
            + 4 * len(self.action_buttons)
            + 10
        )
        compact = available_width < required_width

        self.compact_toolbar = compact
        if compact:
            for button in self.action_buttons.values():
                button.pack_forget()
            self.more_button.configure(text="Actions  ▾", width=10)
        else:
            for button in self.action_buttons.values():
                button.pack(side="left", padx=2, before=self.more_button)
            self.more_button.configure(text="•••", width=3)

    def _create_action_toolbar(self, parent, include_view_controls=True):
        self.action_bar = tk.Frame(
            parent,
            bg=self.colors["surface"],
            highlightbackground=self.colors["border"],
            highlightthickness=1,
            relief="raised",
            bd=1
        )
        self.compact_toolbar = None
        self.action_bar.pack(fill="x", padx=20, pady=(1, 10))
        self.action_bar.bind(
            "<Configure>",
            self._schedule_responsive_layout,
            add="+"
        )

        self.new_button = tk.Menubutton(
            self.action_bar,
            text="＋ New  ▾",
            bg=self.colors["accent"],
            fg=self.colors["accent_text"],
            activebackground="#E6B64F",
            relief="raised",
            bd=1,
            highlightthickness=1,
            highlightbackground="#A87924",
            highlightcolor="#F5D991",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            padx=12,
            pady=8
        )
        self.new_button.bind(
            "<Enter>",
            lambda _event: self.new_button.configure(relief="ridge")
        )
        self.new_button.bind(
            "<Leave>",
            lambda _event: self.new_button.configure(relief="raised")
        )
        new_menu = tk.Menu(self.new_button, tearoff=False)
        new_menu.add_command(label="New folder", command=self.create_new_folder)
        new_menu.add_command(label="New file", command=self.create_new_file)
        self.new_button.configure(menu=new_menu)
        self.new_button.pack(side="left", padx=(0, 8))

        action_specs = (
            ("✂", "Cut", self.cut_selected_item),
            ("▣", "Copy", self.copy_to_clipboard),
            ("▢", "Paste", self.paste_clipboard_item),
            ("A", "Rename", self.rename_selected_item),
            ("↗", "Share", self.share_selected_item),
            ("☆", "Favourite", self.toggle_selected_favorite),
            ("▤", "Move to Trash", self.trash_selected_item),
            ("ⓘ", "Properties", self.show_file_information),
        )
        short_action_labels = {
            "Favourite": "Fav",
            "Move to Trash": "Trash",
            "Properties": "Info",
        }
        self.action_buttons = {}
        for icon, label, command in action_specs:
            button = ttk.Button(
                self.action_bar,
                text=f"{icon} {short_action_labels.get(label, label)}",
                width=8,
                command=command,
                style="Dark.TButton"
            )
            button.pack(side="left", padx=2)
            self.action_buttons[label] = button
            if label == "Move to Trash":
                self.trash_button = button

        self.more_button = ttk.Menubutton(
            self.action_bar,
            text="•••",
            width=3,
            style="Dark.TButton"
        )
        self.more_menu = tk.Menu(self.more_button, tearoff=False)
        for label, command in (
            ("Cut", self.cut_selected_item),
            ("Copy", self.copy_to_clipboard),
            ("Paste", self.paste_clipboard_item),
            ("Rename", self.rename_selected_item),
            ("Share", self.share_selected_item),
            ("Add / remove Favourite", self.toggle_selected_favorite),
            ("Move to Trash", self.trash_selected_item),
            ("Properties", self.show_file_information),
        ):
            self.more_menu.add_command(label=label, command=command)
        self.more_menu.add_separator()
        self.more_menu.add_command(
            label="Copy to folder…",
            command=self.copy_selected_item
        )
        self.more_menu.add_command(
            label="Move to folder…",
            command=self.move_selected_item
        )
        self.more_menu.add_command(
            label="Refresh",
            command=self.refresh_file_view
        )
        self.more_menu.add_command(
            label="Overview",
            command=lambda: self.show_view("Overview")
        )
        self.more_button.configure(menu=self.more_menu)
        self.more_button.pack(side="left", padx=2)

        self.view_controls = None
        if include_view_controls:
            self.view_controls = tk.Frame(
                self.action_bar,
                bg=self.colors["surface"]
            )
            self.view_controls.pack(side="right", padx=(6, 0))
            self.list_view_button = ttk.Button(
                self.view_controls,
                text="☷",
                width=3,
                style="Dark.TButton",
                command=lambda: self.toggle_file_view("list")
            )
            self.list_view_button.pack(side="left", padx=2)
            self.grid_view_button = ttk.Button(
                self.view_controls,
                text="▦",
                width=3,
                style="Dark.TButton",
                command=lambda: self.toggle_file_view("grid")
            )
            self.grid_view_button.pack(side="left", padx=2)
            self._update_file_view_buttons()
        else:
            self.list_view_button = None
            self.grid_view_button = None

        self._queue_responsive_layout()

    def _resize_background(self):
        self.background_resize_job = None
        if not hasattr(self, "background_source"):
            return

        width = max(self.root.winfo_width(), 1)
        height = max(self.root.winfo_height(), 1)
        image = ImageOps.fit(
            self.background_source,
            (width, height),
            method=Image.Resampling.LANCZOS
        )
        self.background_rendered = image
        self.background_image = ImageTk.PhotoImage(image, master=self.root)
        self.background_label.configure(image=self.background_image)
        self._update_sidebar_glass()

    def _update_sidebar_glass(self):
        if not hasattr(self, "sidebar_background_label"):
            return

        background = getattr(self, "background_rendered", None)
        if background is None:
            return

        width = max(self.sidebar.winfo_width(), 238)
        height = max(self.sidebar.winfo_height(), 1)
        x, y = 26, 26
        glass = background.crop((x, y, x + width, y + height))
        if glass.size != (width, height):
            expanded = Image.new("RGB", (width, height), "#17191B")
            expanded.paste(glass, (0, 0))
            glass = expanded

        glass = glass.filter(ImageFilter.GaussianBlur(0.65)).convert("RGBA")
        tint = Image.new("RGBA", glass.size, (19, 20, 23, 72))
        glass = Image.alpha_composite(glass, tint)

        highlight = ImageDraw.Draw(glass)
        highlight.line(
            (0, 1, width - 1, 1),
            fill=(255, 246, 220, 35),
            width=1
        )
        highlight.line(
            (width - 2, 0, width - 2, height),
            fill=(248, 219, 158, 95),
            width=1
        )
        highlight.line(
            (width - 1, 0, width - 1, height),
            fill=(8, 9, 11, 130),
            width=1
        )

        corner_mask = Image.new("L", (width, height), 0)
        ImageDraw.Draw(corner_mask).rounded_rectangle(
            (0, 0, width - 1, height - 1),
            radius=10,
            fill=255
        )
        glass.putalpha(corner_mask)
        self.sidebar_glass_rendered = glass.copy()
        self.sidebar_glass_image = ImageTk.PhotoImage(glass, master=self.root)
        self.sidebar_background_label.configure(image=self.sidebar_glass_image)
        self._update_quick_access_glass()

    def _update_quick_access_glass(self):
        if not hasattr(self, "quick_access_background_label"):
            return

        glass = getattr(self, "sidebar_glass_rendered", None)
        if glass is None:
            return

        frame = self.quick_access_frame
        width = frame.winfo_width()
        height = frame.winfo_height()
        if width <= 1 or height <= 1:
            return
        x, y = frame.winfo_x(), frame.winfo_y()
        background = glass.crop((x, y, x + width, y + height))
        self.quick_access_glass_image = ImageTk.PhotoImage(
            background,
            master=self.root
        )
        self.quick_access_background_label.configure(
            image=self.quick_access_glass_image
        )

    @staticmethod
    def _gold_button_image(hover=False, width=214, height=40):
        if hover:
            stops = (
                (0.0, (199, 157, 76)),
                (0.48, (151, 111, 43)),
                (1.0, (103, 73, 29)),
            )
        else:
            stops = (
                (0.0, (255, 224, 149)),
                (0.43, (224, 174, 76)),
                (1.0, (169, 108, 27)),
            )

        image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        pixels = image.load()
        for y in range(height):
            position = y / max(height - 1, 1)
            for index in range(len(stops) - 1):
                start, first = stops[index]
                end, second = stops[index + 1]
                if position <= end:
                    blend = (position - start) / (end - start)
                    color = tuple(
                        round(
                            first[channel]
                            + (second[channel] - first[channel]) * blend
                        )
                        for channel in range(3)
                    )
                    break
            for x in range(width):
                pixels[x, y] = (*color, 255)

        mask = Image.new("L", (width, height), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, width - 1, height - 1),
            radius=8,
            fill=255
        )
        image.putalpha(mask)

        shine = ImageDraw.Draw(image)
        shine.line(
            (9, 1, width - 10, 1),
            fill=(255, 249, 224, 160 if not hover else 95),
            width=1
        )
        shine.line(
            (10, height - 2, width - 11, height - 2),
            fill=(78, 49, 13, 105),
            width=1
        )
        shine.line(
            (3, 10, 3, height - 11),
            fill=(255, 242, 195, 115 if not hover else 80),
            width=1
        )
        return image

    def _navigation_row_image(self, icon, label, state):
        if state == "idle":
            image = Image.new("RGBA", (214, 40), (0, 0, 0, 0))
            color = (232, 229, 223, 255)
        else:
            image = self._gold_button_image(hover=state == "hover")
            color = (
                (245, 233, 206, 255)
                if state == "hover"
                else (37, 26, 8, 255)
            )

        draw = ImageDraw.Draw(image)
        try:
            icon_font = ImageFont.truetype("seguisym.ttf", 16)
        except OSError:
            icon_font = ImageFont.load_default()
        try:
            label_font = ImageFont.truetype("segoeui.ttf", 13)
        except OSError:
            label_font = ImageFont.load_default()
        draw.text((18, 10), icon, font=icon_font, fill=color)
        draw.text((46, 11), label, font=label_font, fill=color)
        return ImageTk.PhotoImage(image, master=self.root)

    def create_layout(self):
        self.container_shadow = tk.Frame(
            self.root,
            bg="#100D08",
            highlightbackground="#5B4829",
            highlightthickness=1
        )
        self.container_shadow.place(
            x=32,
            y=32,
            relwidth=1,
            relheight=1,
            width=-44,
            height=-44
        )
        self.container = tk.Frame(
            self.root,
            bg="#111111",
            highlightbackground="#8A7040",
            highlightthickness=1
        )
        self.container.place(
            x=26,
            y=26,
            relwidth=1,
            relheight=1,
            width=-52,
            height=-52
        )
        self.container.bind(
            "<Configure>",
            self._schedule_responsive_layout,
            add="+"
        )

        self.create_sidebar()
        self.create_main_content()

    def create_sidebar(self):
        self.sidebar = tk.Frame(
            self.container,
            bg=self.sidebar_surface,
            width=238,
            highlightbackground="#75603A",
            highlightcolor="#E1C98C",
            highlightthickness=1
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self.sidebar_background_label = tk.Label(
            self.sidebar,
            bg=self.sidebar_surface,
            bd=0,
            highlightthickness=0
        )
        self.sidebar_background_label.place(x=0, y=0, relwidth=1, relheight=1)
        self.sidebar_background_label.lower()
        self.sidebar_nav_images = {}

        brand = tk.Frame(self.sidebar, bg=self.sidebar_surface)
        brand.pack(fill="x", padx=20, pady=(23, 24))
        tk.Label(
            brand,
            image=self.icon_provider.folder_icon(self.base_directory, 32),
            bg=self.sidebar_surface,
        ).pack(side="left", padx=(0, 10))
        brand_text = tk.Frame(brand, bg=self.sidebar_surface)
        brand_text.pack(side="left", fill="x", expand=True)
        tk.Label(
            brand_text,
            text="File Manager",
            bg=self.sidebar_surface,
            fg="#F4F1EA",
            font=("Segoe UI", 13, "bold")
        ).pack(anchor="w")
        tk.Label(
            brand_text,
            text="Organise • Access • Manage",
            bg=self.sidebar_surface,
            fg="#9B9B9C",
            font=("Segoe UI", 8)
        ).pack(anchor="w", pady=(2, 0))

        nav_specs = [
            ("⌂", "Home", "Home"),
            ("▤", "All Files", "My Files"),
            ("◷", "Recent Files", "Recent Files"),
            ("★", "Favourites", "Favorites"),
        ]
        for icon, label, view_name in nav_specs:
            self.sidebar_nav_images[view_name] = {
                state: self._navigation_row_image(icon, label, state)
                for state in ("idle", "active", "hover")
            }
            button = tk.Button(
                self.sidebar,
                text=f"{icon}   {label}",
                anchor="w",
                bg=self.sidebar_surface,
                fg="#E8E5DF",
                activebackground="#55421F",
                activeforeground="#F1C55F",
                relief="flat",
                bd=0,
                highlightthickness=1,
                highlightbackground="#62543B",
                highlightcolor="#E1C98C",
                font=("Segoe UI", 10),
                cursor="hand2",
                takefocus=True,
                padx=0,
                pady=0,
                image=self.sidebar_nav_images[view_name]["idle"],
                compound="none",
                command=lambda selected_view=view_name: self.show_view(
                    selected_view
                )
            )
            button.pack(fill="x", padx=12, pady=2)
            button.bind(
                "<Enter>",
                lambda _event, name=view_name: self._set_navigation_hover(
                    name,
                    True
                )
            )
            button.bind(
                "<Leave>",
                lambda _event, name=view_name: self._set_navigation_hover(
                    name,
                    False
                )
            )
            self.navigation_buttons[view_name] = button

        tk.Frame(
            self.sidebar,
            bg="#62543B",
            height=1
        ).pack(fill="x", padx=18, pady=(12, 13))

        self.sidebar_directory_buttons = {}
        for label in ("Documents", "Downloads", "Pictures", "Music", "Videos"):
            directory = Path.home() / label
            category_button = tk.Button(
                self.sidebar,
                text=label,
                image=self.icon_provider.folder_icon(directory, 20),
                compound="left",
                anchor="w",
                bg=self.sidebar_surface,
                fg="#E8E5DF",
                activebackground="#49391F",
                activeforeground="#F1C55F",
                relief="flat",
                bd=0,
                highlightthickness=1,
                highlightbackground="#62543B",
                highlightcolor="#E1C98C",
                font=("Segoe UI", 9),
                cursor="hand2",
                takefocus=True,
                padx=16,
                pady=6,
                command=lambda path=directory: self.navigate_to_directory(path)
            )
            category_button.pack(fill="x", padx=12, pady=1)
            self.category_buttons[label] = category_button
            self.sidebar_directory_buttons[category_button] = directory
            self._bind_sidebar_hover(category_button)

        self.sidebar_nav_images["Trash"] = {
            state: self._navigation_row_image("▤", "Trash", state)
            for state in ("idle", "active", "hover")
        }
        trash_button = tk.Button(
            self.sidebar,
            text="Trash",
            image=self.icon_provider.special_icon("trash", 20),
            compound="left",
            anchor="w",
            bg=self.sidebar_surface,
            fg="#E8E5DF",
            activebackground="#55421F",
            activeforeground="#F1C55F",
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground="#62543B",
            highlightcolor="#E1C98C",
            font=("Segoe UI", 10),
            cursor="hand2",
            takefocus=True,
            padx=16,
            pady=8,
            command=lambda: self.show_view("Trash")
        )
        trash_button.pack(fill="x", padx=12, pady=1)
        trash_button.bind(
            "<Enter>",
            lambda _event: self._set_navigation_hover("Trash", True)
        )
        trash_button.bind(
            "<Leave>",
            lambda _event: self._set_navigation_hover("Trash", False)
        )
        self.navigation_buttons["Trash"] = trash_button
        self._update_navigation_buttons()

        tk.Frame(
            self.sidebar,
            bg="#62543B",
            height=1
        ).pack(fill="x", padx=18, pady=(9, 10))

        tk.Label(
            self.sidebar,
            text="QUICK ACCESS",
            bg=self.sidebar_surface,
            fg="#E5B94F",
            font=("Segoe UI", 9, "bold")
        ).pack(anchor="w", padx=21, pady=(0, 5))

        self.quick_access_frame = tk.Frame(
            self.sidebar,
            bg=self.sidebar_surface
        )
        self.quick_access_frame.pack(fill="x")
        self._render_quick_access()

        tk.Label(
            self.sidebar,
            text="OBSIDIAN & CHAMPAGNE",
            bg=self.sidebar_surface,
            fg="#6E7072",
            font=("Segoe UI", 8)
        ).pack(side="bottom", pady=18)
        self.root.after_idle(self._update_sidebar_glass)

    def _set_navigation_hover(self, name, hovered):
        if hovered:
            self.sidebar_hovered = name
        elif self.sidebar_hovered == name:
            self.sidebar_hovered = None
        self._update_navigation_buttons()

    def _update_navigation_buttons(self):
        if not hasattr(self, "sidebar_nav_images"):
            return
        for name, button in self.navigation_buttons.items():
            selected = name == self.active_navigation
            hovered = name == self.sidebar_hovered
            image_name = (
                "active" if selected else "hover" if hovered else "idle"
            )
            if selected:
                foreground = "#251A08"
            elif hovered:
                foreground = "#F5E9CE"
            else:
                foreground = "#E8E5DF"
            button.configure(
                image=self.sidebar_nav_images[name][image_name],
                compound="none",
                bg=self.sidebar_surface,
                fg=foreground,
                activebackground="#49391F",
                activeforeground="#F1C55F",
                padx=0,
                pady=0
            )

    def _bind_sidebar_hover(self, button):
        button.bind(
            "<Enter>",
            lambda _event: self._set_sidebar_directory_hover(button, True)
        )
        button.bind(
            "<Leave>",
            lambda _event: self._set_sidebar_directory_hover(button, False)
        )

    def _set_sidebar_directory_hover(self, button, hovered):
        if hovered:
            self.sidebar_directory_hovered = button
        elif self.sidebar_directory_hovered is button:
            self.sidebar_directory_hovered = None
        self._update_sidebar_directory_buttons()

    def _update_sidebar_directory_buttons(self):
        if not hasattr(self, "sidebar_directory_buttons"):
            return
        current_path = os.path.normcase(
            os.path.abspath(str(self.current_directory))
        )
        for button, directory in self.sidebar_directory_buttons.items():
            active = current_path == os.path.normcase(
                os.path.abspath(str(directory))
            )
            hovered = button is self.sidebar_directory_hovered
            button.configure(
                bg=(
                    "#55421F"
                    if active
                    else "#49391F" if hovered else self.sidebar_surface
                ),
                fg=(
                    "#F1C55F"
                    if active or hovered
                    else "#E8E5DF"
                )
            )

    def _render_quick_access(self):
        for button in self.quick_access_directory_buttons:
            self.sidebar_directory_buttons.pop(button, None)
        self.quick_access_directory_buttons = {}
        for child in self.quick_access_frame.winfo_children():
            child.destroy()

        self.quick_access_background_label = tk.Label(
            self.quick_access_frame,
            bg=self.sidebar_surface,
            bd=0,
            highlightthickness=0
        )
        self.quick_access_background_label.place(
            x=0,
            y=0,
            relwidth=1,
            relheight=1
        )
        self.quick_access_background_label.lower()

        header = tk.Frame(self.quick_access_frame, bg=self.sidebar_surface)
        header.pack(fill="x")
        tk.Label(
            header,
            text="",
            bg=self.sidebar_surface
        ).pack(side="left", fill="x", expand=True)
        tk.Button(
            header,
            text="+",
            command=self.add_quick_access,
            bg="#C99128",
            fg="#17191B",
            activebackground="#E6B64F",
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground="#A87924",
            highlightcolor="#F5D991",
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            takefocus=True,
            width=2
        ).pack(side="right", padx=(0, 20), pady=(0, 4))

        for label, directory in self.quick_access_paths:
            button = tk.Button(
                self.quick_access_frame,
                text=label,
                image=self.icon_provider.folder_icon(directory, 18),
                compound="left",
                anchor="w",
                bg=self.sidebar_surface,
                fg="#E8E5DF",
                activebackground="#49391F",
                activeforeground="#F1C55F",
                relief="flat",
                bd=0,
                highlightthickness=1,
                highlightbackground="#62543B",
                highlightcolor="#E1C98C",
                font=("Segoe UI", 9),
                cursor="hand2",
                takefocus=True,
                padx=16,
                pady=6,
                command=lambda path=directory: self.navigate_to_directory(path)
            )
            button.pack(fill="x", padx=12, pady=1)
            self.quick_access_directory_buttons[button] = directory
            self.sidebar_directory_buttons[button] = directory
            self._bind_sidebar_hover(button)
        self._update_sidebar_directory_buttons()
        self.root.after_idle(self._update_quick_access_glass)

    def create_main_content(self):
        self.content = tk.Frame(
            self.container,
            bg=self.colors["main"]
        )
        self.content.pack(
            side="left",
            fill="both",
            expand=True
        )

        self.topbar = tk.Frame(
            self.content,
            bg=self.colors["panel"],
            height=64,
            relief="raised",
            bd=1,
            highlightbackground=self.colors["border"],
            highlightthickness=1
        )
        self.topbar.pack(fill="x")
        self.topbar.pack_propagate(False)
        self.search_box = tk.Frame(
            self.topbar,
            bg=self.colors["input"],
            highlightbackground=self.colors["border"],
            highlightthickness=1,
            relief="sunken",
            bd=1
        )
        self.search_box.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(20, 12),
            pady=12
        )
        self.search_icon = tk.Label(
            self.search_box,
            text="⌕",
            bg=self.colors["input"],
            fg=self.colors["text"],
            font=("Segoe UI", 17)
        )
        self.search_icon.pack(side="left", padx=(12, 4))
        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(
            self.search_box,
            textvariable=self.search_var,
            bg=self.colors["input"],
            fg=self.colors["text"],
            insertbackground=self.colors["text"],
            relief="flat",
            font=("Segoe UI", 10)
        )
        self.search_entry.pack(side="left", fill="both", expand=True, ipady=5)
        self.search_entry.insert(0, "Search files, folders...")
        self.search_entry.configure(fg=self.colors["muted"])
        self.search_placeholder = True
        self.search_entry.bind("<FocusIn>", self._clear_search_placeholder)
        self.search_entry.bind("<FocusOut>", self._restore_search_placeholder)
        self.search_entry.bind("<Return>", self._search_from_enter)
        ttk.Button(
            self.search_box,
            text="Search",
            command=self.start_search,
            style="Dark.TButton"
        ).pack(side="right", padx=5, pady=4)
        ttk.Button(
            self.search_box,
            text="×",
            width=2,
            command=self.clear_search,
            style="Dark.TButton"
        ).pack(side="right", padx=2, pady=4)

        self.controls = tk.Frame(self.topbar, bg=self.colors["panel"])
        self.controls.pack(side="right", padx=(0, 18))
        self.light_theme_button = ttk.Button(
            self.controls,
            text="☼",
            width=3,
            style="Dark.TButton",
            command=lambda: self.set_theme("light")
        )
        self.light_theme_button.pack(side="left", padx=2)
        self.dark_theme_button = ttk.Button(
            self.controls,
            text="☾",
            width=3,
            style="Dark.TButton",
            command=lambda: self.set_theme("dark")
        )
        self.dark_theme_button.pack(side="left", padx=2)
        self._update_theme_buttons()
        self.theme_separator = tk.Frame(
            self.controls,
            bg=self.colors["border"],
            width=1
        )
        self.theme_separator.pack(
            side="left",
            fill="y",
            padx=8,
            pady=8
        )
        ttk.Button(
            self.controls,
            text="♧",
            width=3,
            style="Dark.TButton",
            command=lambda: self.show_view("Recent Activity")
        ).pack(side="left", padx=2)

        self.view_container = tk.Frame(
            self.content,
            bg=self.colors["main"]
        )
        self.view_container.pack(fill="both", expand=True)

    def show_view(self, view_name):
        renderers = {
            "Overview": self.create_overview_view,
            "Home": self.create_home_view,
            "My Files": self.create_workspace,
            "All Files": self.create_workspace,
            "Recent Activity": self.create_recent_activity_view,
            "Recent Files": self.create_recent_files_view,
            "Trash": self.create_trash_view,
            "Favorites": self.create_favorites_view,
            "Favourites": self.create_favorites_view,
        }
        renderer = renderers.get(view_name)
        if renderer is None:
            raise ValueError(f"Unknown application view: {view_name}")

        aliases = {
            "All Files": "My Files",
            "Favourites": "Favorites",
        }
        requested_view = view_name
        view_name = aliases.get(view_name, view_name)
        self.search_generation += 1
        self.directory_load_generation = (
            getattr(self, "directory_load_generation", 0) + 1
        )
        self.directory_load_in_progress = False
        self.file_render_generation = (
            getattr(self, "file_render_generation", 0) + 1
        )
        self.file_render_in_progress = False
        self.summary_generation = getattr(self, "summary_generation", 0) + 1
        pending_render = getattr(self, "file_render_job", None)
        if pending_render is not None and self.root is not None:
            try:
                self.root.after_cancel(pending_render)
            except tk.TclError:
                logger.debug("File render callback already completed")
        self.file_render_job = None
        self._cancel_responsive_layout()
        self.action_bar = None
        self.back_button = None
        self.forward_button = None
        self.up_button = None
        self.new_button = None
        self.more_button = None
        self.action_buttons = {}
        self.view_controls = None
        self.list_view_button = None
        self.grid_view_button = None
        self.home_tree = None
        self.file_tree = None
        self.trash_tree = None
        self.current_view = view_name
        self.active_navigation = (
            requested_view
            if requested_view in self.navigation_buttons
            else view_name
        )
        self.grid_cards = {}
        self.selected_item_path = None
        for child in self.view_container.winfo_children():
            child.destroy()
        if hasattr(self, "icon_provider"):
            self.icon_provider.clear_thumbnail_cache()

        if hasattr(self, "sidebar_nav_images"):
            self._update_navigation_buttons()
        else:
            for name, button in self.navigation_buttons.items():
                selected = name == self.active_navigation
                button.configure(
                    bg="#55421F" if selected else "#17191B",
                    fg="#F1C55F" if selected else "#E8E5DF",
                    activebackground="#393126",
                    activeforeground="#F1C55F"
                )

        renderer()

    def set_theme(self, theme_name):
        if theme_name not in {"light", "dark"} or theme_name == self.theme_name:
            return

        current_view = self.current_view
        active_search_query = self.active_search_query
        self.theme_name = theme_name
        self.colors = self._get_theme_colors()
        self.setup_styles()
        self.content.configure(bg=self.colors["main"])
        self.topbar.configure(bg=self.colors["panel"])
        self.view_container.configure(bg=self.colors["main"])
        self.search_entry.configure(
            bg=self.colors["input"],
            fg=self.colors["muted"] if self.search_placeholder else self.colors["text"],
            insertbackground=self.colors["text"]
        )
        self.search_box.configure(
            bg=self.colors["input"],
            highlightbackground=self.colors["border"]
        )
        self.search_icon.configure(
            bg=self.colors["input"],
            fg=self.colors["text"]
        )
        self.controls.configure(bg=self.colors["panel"])
        self._update_theme_buttons()
        self.theme_separator.configure(bg=self.colors["border"])
        active_navigation = self.active_navigation
        self.show_view(current_view)
        if current_view == "My Files" and active_search_query:
            self.search_var.set(active_search_query)
            self.search_placeholder = False
            self.search_entry.configure(fg=self.colors["text"])
            self.start_search()
        if active_navigation in self.navigation_buttons:
            self.active_navigation = active_navigation
            if hasattr(self, "sidebar_nav_images"):
                self._update_navigation_buttons()
            else:
                for name, button in self.navigation_buttons.items():
                    selected = name == active_navigation
                    button.configure(
                        bg="#55421F" if selected else "#17191B",
                        fg="#F1C55F" if selected else "#E8E5DF",
                        activebackground="#393126",
                        activeforeground="#F1C55F"
                    )

        try:
            self.database.set_preference("theme", theme_name)
        except sqlite3.Error as error:
            logger.exception("Theme preference could not be saved: %s", error)
            messagebox.showwarning(
                "Theme Not Saved",
                "The theme changed, but the preference could not be saved.",
                parent=self.root
            )

    def _update_theme_buttons(self):
        if not hasattr(self, "light_theme_button"):
            return
        self.light_theme_button.configure(
            style=(
                "Accent.TButton"
                if self.theme_name == "light"
                else "Dark.TButton"
            )
        )
        self.dark_theme_button.configure(
            style=(
                "Accent.TButton"
                if self.theme_name == "dark"
                else "Dark.TButton"
            )
        )

    def _clear_search_placeholder(self, _event=None):
        if self.search_placeholder:
            self.search_entry.delete(0, "end")
            self.search_entry.configure(fg=self.colors["text"])
            self.search_placeholder = False

    def _restore_search_placeholder(self, _event=None):
        if not self.search_entry.get().strip():
            self.search_entry.delete(0, "end")
            self.search_entry.insert(0, "Search files, folders...")
            self.search_entry.configure(fg=self.colors["muted"])
            self.search_placeholder = True

    def _focus_search(self, _event=None):
        self.search_entry.focus_set()
        if self.search_placeholder:
            self.search_entry.delete(0, "end")
            self.search_placeholder = False
        self.search_entry.select_range(0, "end")
        self.search_entry.configure(fg=self.colors["text"])
        return "break"

    def _refresh_current_view(self, _event=None):
        self.refresh_file_view()
        return "break"

    def _go_back_shortcut(self, _event=None):
        self.go_back()
        return "break"

    def _go_forward_shortcut(self, _event=None):
        self.go_forward()
        return "break"

    def _go_up_shortcut(self, _event=None):
        self.go_up()
        return "break"

    def add_quick_access(self):
        selected = filedialog.askdirectory(
            title="Add a Quick Access folder",
            mustexist=True,
            parent=self.root
        )
        if not selected:
            return

        directory = Path(selected).resolve()
        if any(path.resolve() == directory for _, path in self.quick_access_paths):
            messagebox.showinfo(
                "Quick Access",
                "That folder is already in Quick Access.",
                parent=self.root
            )
            return

        self.quick_access_paths.append((directory.name, directory))
        self._render_quick_access()

    def create_overview_view(self):
        panel = tk.Frame(
            self.view_container,
            bg=self.colors["panel"],
            highlightbackground=self.colors["border"],
            highlightthickness=1
        )
        panel.pack(fill="both", expand=True)

        tk.Label(
            panel,
            text="OVERVIEW",
            bg=self.colors["panel"],
            fg=self.colors["accent"],
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", padx=24, pady=(22, 12))

        try:
            directory_items = self.file_manager.list_directory(
                self.current_directory
            )
            folder_count = sum(item.is_dir() for item in directory_items)
            file_count = len(directory_items) - folder_count
        except (OSError, FileOperationError) as error:
            directory_items = []
            folder_count = "—"
            file_count = "—"
            self._show_operation_error("Overview", error)

        try:
            stats = self.database.get_dashboard_stats()
            recent_activities = self.database.get_recent_activities(5)
        except sqlite3.Error as error:
            stats = {
                "favorites": "—",
                "activities": 0,
                "trashed_items": "—",
            }
            recent_activities = []
            self._show_operation_error("Database Error", error)

        cards = tk.Frame(panel, bg=self.colors["panel"])
        cards.pack(fill="x", padx=18, pady=(0, 20))
        card_data = (
            ("FILES", str(file_count)),
            ("FOLDERS", str(folder_count)),
            ("IN TRASH", str(stats["trashed_items"])),
            ("FAVORITES", str(stats["favorites"])),
        )
        for column, (title, value) in enumerate(card_data):
            cards.grid_columnconfigure(column, weight=1)
            card = tk.Frame(
                cards,
                bg=self.colors["surface"],
                highlightbackground=self.colors["border"],
                highlightthickness=1
            )
            card.grid(
                row=0,
                column=column,
                sticky="nsew",
                padx=6,
                pady=4
            )
            tk.Label(
                card,
                text=title,
                bg=self.colors["surface"],
                fg=self.colors["muted"],
                font=("Segoe UI", 8, "bold")
            ).pack(anchor="w", padx=14, pady=(12, 4))
            tk.Label(
                card,
                text=value,
                bg=self.colors["surface"],
                fg=self.colors["text"],
                font=("Georgia", 20)
            ).pack(anchor="w", padx=14, pady=(0, 12))

        tk.Label(
            panel,
            text=f"Current location: {self.current_directory}",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 9)
        ).pack(anchor="w", padx=24, pady=(0, 16))

        tk.Label(
            panel,
            text="RECENT ACTIVITY",
            bg=self.colors["panel"],
            fg=self.colors["accent"],
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", padx=24, pady=(0, 8))

        activity_frame = tk.Frame(panel, bg=self.colors["panel"])
        activity_frame.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        activity_tree = ttk.Treeview(
            activity_frame,
            columns=("action", "item_path", "created_at"),
            show="headings",
            height=6
        )
        for column, heading, width in (
            ("action", "ACTION", 120),
            ("item_path", "ITEM", 380),
            ("created_at", "TIME", 180),
        ):
            activity_tree.heading(column, text=heading)
            activity_tree.column(column, width=width, stretch=True)
        for activity in recent_activities:
            activity_tree.insert(
                "",
                "end",
                values=(
                    activity["action"],
                    activity["item_path"],
                    activity["created_at"],
                )
            )
        if not recent_activities:
            self._create_centered_empty_state(
                activity_frame,
                "No recent activity yet."
            )
        activity_tree.pack(side="left", fill="both", expand=True)
        activity_scrollbar = ttk.Scrollbar(
            activity_frame,
            orient="vertical",
            command=activity_tree.yview
        )
        activity_scrollbar.pack(side="right", fill="y")
        activity_tree.configure(yscrollcommand=activity_scrollbar.set)
        activity_horizontal_scrollbar = ttk.Scrollbar(
            panel,
            orient="horizontal",
            command=activity_tree.xview
        )
        activity_horizontal_scrollbar.pack(fill="x", padx=18, pady=(0, 12))
        activity_tree.configure(
            xscrollcommand=activity_horizontal_scrollbar.set
        )

    def _get_home_recent_items(self):
        folders = []
        files = []
        seen_folders = set()
        seen_files = set()

        for activity in self.database.get_recent_activities(500):
            action = activity["action"]
            if action not in {"OPEN_FOLDER", "OPEN_FILE"}:
                continue

            path = Path(activity["item_path"]).expanduser()
            try:
                if action == "OPEN_FOLDER" and path.is_dir():
                    resolved = path.resolve()
                    key = os.path.normcase(str(resolved))
                    if key not in seen_folders:
                        folders.append((resolved, activity["created_at"]))
                        seen_folders.add(key)
                elif action == "OPEN_FILE" and path.is_file():
                    resolved = path.resolve()
                    key = os.path.normcase(str(resolved))
                    if key not in seen_files:
                        files.append((resolved, activity["created_at"]))
                        seen_files.add(key)
            except OSError:
                logger.warning("Skipping inaccessible recent item: %s", path)

        return folders[:3], files

    def create_home_view(self):
        panel = tk.Frame(
            self.view_container,
            bg=self.colors["panel"],
            highlightbackground=self.colors["border"],
            highlightthickness=1
        )
        panel.pack(fill="both", expand=True)

        header = tk.Frame(panel, bg=self.colors["panel"])
        header.pack(fill="x", padx=24, pady=(20, 14))
        heading = tk.Frame(header, bg=self.colors["panel"])
        heading.pack(side="left", fill="x", expand=True)
        tk.Label(
            heading,
            text="HOME",
            bg=self.colors["panel"],
            fg=self.colors["accent"],
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w")
        tk.Label(
            heading,
            text="Your recently opened folders and files",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 9)
        ).pack(anchor="w", pady=(3, 0))
        ttk.Button(
            header,
            text="Browse All Files",
            command=lambda: self.show_view("My Files"),
            style="Accent.TButton"
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            header,
            text="Open Selected",
            command=self.open_home_selected_item,
            style="Dark.TButton"
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            header,
            text="Refresh",
            command=lambda: self.show_view("Home"),
            style="Dark.TButton"
        ).pack(side="right")

        self._create_action_toolbar(panel, include_view_controls=False)

        table_frame = tk.Frame(panel, bg=self.colors["panel"])
        table_frame.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        self.home_tree = ttk.Treeview(
            table_frame,
            columns=("type", "last_opened", "path"),
            show="tree headings",
            selectmode="browse"
        )
        self.home_tree.heading("#0", text="NAME")
        self.home_tree.column("#0", width=300, minwidth=150, stretch=True)
        for column, title, width in (
            ("type", "TYPE", 150),
            ("last_opened", "LAST OPENED", 210),
            ("path", "", 0),
        ):
            self.home_tree.heading(column, text=title)
            self.home_tree.column(
                column,
                width=width,
                minwidth=0 if column == "path" else 80,
                stretch=column != "path"
            )
        self.home_tree.column("path", width=0, minwidth=0, stretch=False)
        self.home_tree.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.home_tree.yview
        )
        scrollbar.pack(side="right", fill="y")
        self.home_tree.configure(yscrollcommand=scrollbar.set)
        horizontal_scrollbar = ttk.Scrollbar(
            panel,
            orient="horizontal",
            command=self.home_tree.xview
        )
        horizontal_scrollbar.pack(fill="x", padx=18, pady=(0, 12))
        self.home_tree.configure(xscrollcommand=horizontal_scrollbar.set)
        self.home_tree.bind("<Double-1>", self.open_home_selected_item)
        self.home_tree.bind("<Return>", self.open_home_selected_item)

        self.home_empty_state = tk.Label(
            table_frame,
            text="",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 10)
        )
        self.home_empty_state.place(relx=0.5, rely=0.5, anchor="center")

        try:
            folders, files = self._get_home_recent_items()
        except sqlite3.Error as error:
            self.home_empty_state.configure(
                text="Recent items are unavailable."
            )
            self._show_operation_error("Home", error)
            return

        for path, last_opened in folders + files:
            item_type = "Folder" if path.is_dir() else self._get_file_type(path)
            self.home_tree.insert(
                "",
                "end",
                iid=str(path),
                text=path.name or str(path),
                image=self.icon_provider.path_icon(path, 24),
                values=(
                    item_type,
                    self._format_activity_timestamp(last_opened),
                    str(path),
                )
            )

        if folders or files:
            self.home_empty_state.place_forget()
        else:
            self.home_empty_state.configure(
                text="No recently opened folders or files."
            )

    def open_home_selected_item(self, _event=None):
        home_tree = getattr(self, "home_tree", None)
        if (
            getattr(self, "current_view", "Home") != "Home"
            or not self._widget_exists(home_tree)
        ):
            return "break"
        if _event is not None:
            row_id = home_tree.identify_row(_event.y)
            if row_id:
                home_tree.selection_set(row_id)
                home_tree.focus(row_id)
        selected = home_tree.selection()
        if not selected:
            if _event is None:
                messagebox.showwarning(
                    "No Selection",
                    "Select a recent folder or file to open.",
                    parent=self.root
                )
            return "break"
        values = home_tree.item(selected[0], "values")
        if not values or len(values) < 3:
            return "break"

        item = Path(values[2])
        if item.is_dir():
            self.navigate_to_directory(item)
        else:
            self.open_file_item(item)
        return "break"

    @staticmethod
    def _format_activity_timestamp(timestamp):
        try:
            parsed = datetime.fromisoformat(str(timestamp))
        except (TypeError, ValueError):
            return str(timestamp)
        return parsed.strftime("%b %d, %Y  %I:%M %p")

    def _create_centered_empty_state(self, parent, message):
        label = tk.Label(
            parent,
            text=message,
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 10)
        )
        label.place(relx=0.5, rely=0.5, anchor="center")
        return label

    def create_recent_activity_view(self):
        panel = tk.Frame(
            self.view_container,
            bg=self.colors["panel"],
            highlightbackground=self.colors["border"],
            highlightthickness=1
        )
        panel.pack(fill="both", expand=True)
        tk.Label(
            panel,
            text="RECENT ACTIVITY",
            bg=self.colors["panel"],
            fg=self.colors["accent"],
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", padx=24, pady=(22, 14))

        table_frame = tk.Frame(panel, bg=self.colors["panel"])
        table_frame.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        activity_tree = ttk.Treeview(
            table_frame,
            columns=("action", "item_path", "created_at"),
            show="headings"
        )
        for column, heading, width in (
            ("action", "ACTION", 140),
            ("item_path", "ITEM PATH", 440),
            ("created_at", "DATE AND TIME", 190),
        ):
            activity_tree.heading(column, text=heading)
            activity_tree.column(column, width=width, stretch=True)
        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=activity_tree.yview
        )
        activity_tree.configure(yscrollcommand=scrollbar.set)
        activity_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        try:
            activities = self.database.get_recent_activities(200)
        except sqlite3.Error as error:
            self._show_operation_error("Activity Error", error)
            self._create_centered_empty_state(
                table_frame,
                "Activity is unavailable."
            )
            return

        for activity in activities:
            activity_tree.insert(
                "",
                "end",
                values=(
                    activity["action"],
                    activity["item_path"],
                    activity["created_at"],
                )
            )
        if not activities:
            self._create_centered_empty_state(
                table_frame,
                "No activity has been recorded yet."
            )

        horizontal_scrollbar = ttk.Scrollbar(
            panel,
            orient="horizontal",
            command=activity_tree.xview
        )
        horizontal_scrollbar.pack(fill="x", padx=18, pady=(0, 12))
        activity_tree.configure(xscrollcommand=horizontal_scrollbar.set)

    def create_trash_view(self):
        panel = tk.Frame(
            self.view_container,
            bg=self.colors["panel"],
            highlightbackground=self.colors["border"],
            highlightthickness=1
        )
        panel.pack(fill="both", expand=True)
        toolbar = tk.Frame(panel, bg=self.colors["panel"])
        toolbar.pack(fill="x", padx=22, pady=(18, 12))
        tk.Label(
            toolbar,
            text="TRASH",
            bg=self.colors["panel"],
            fg=self.colors["accent"],
            font=("Segoe UI", 10, "bold")
        ).pack(side="left")
        ttk.Button(
            toolbar,
            text="Refresh",
            command=self.refresh_trash_view,
            style="Dark.TButton"
        ).pack(side="right", padx=4)
        ttk.Button(
            toolbar,
            text="Restore Selected",
            command=self.restore_selected_item,
            style="Accent.TButton"
        ).pack(side="right", padx=4)
        ttk.Button(
            toolbar,
            text="Delete Permanently",
            command=self.permanently_delete_selected_item,
            style="Dark.TButton"
        ).pack(side="right", padx=4)

        columns = ("name", "type", "original_path", "trashed_at", "trash_path")
        table_frame = tk.Frame(panel, bg=self.colors["panel"])
        table_frame.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        self.trash_tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="tree headings",
            selectmode="browse"
        )
        self.trash_tree.heading("#0", text="")
        self.trash_tree.column(
            "#0",
            width=34,
            minwidth=34,
            stretch=False,
            anchor="center"
        )
        for column, heading, width in (
            ("name", "ITEM", 180),
            ("type", "TYPE", 90),
            ("original_path", "ORIGINAL LOCATION", 390),
            ("trashed_at", "DELETED", 180),
            ("trash_path", "", 0),
        ):
            self.trash_tree.heading(column, text=heading)
            self.trash_tree.column(
                column,
                width=width,
                stretch=column != "trash_path"
            )
        self.trash_tree.column("trash_path", minwidth=0, width=0, stretch=False)

        self.trash_tree.pack(
            side="left",
            fill="both",
            expand=True
        )
        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.trash_tree.yview
        )
        scrollbar.pack(side="right", fill="y")
        self.trash_tree.configure(yscrollcommand=scrollbar.set)
        horizontal_scrollbar = ttk.Scrollbar(
            panel,
            orient="horizontal",
            command=self.trash_tree.xview
        )
        horizontal_scrollbar.pack(fill="x", padx=18, pady=(0, 12))
        self.trash_tree.configure(xscrollcommand=horizontal_scrollbar.set)
        self.trash_empty_state = tk.Label(
            table_frame,
            text="",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 10)
        )
        self.trash_empty_state.place(relx=0.5, rely=0.5, anchor="center")
        self.refresh_trash_view()

    def refresh_trash_view(self):
        existing_rows = self.trash_tree.get_children()
        if existing_rows:
            self.trash_tree.delete(*existing_rows)
        self.icon_provider.clear_thumbnail_cache()

        try:
            trashed_items = self.get_trashed_items()
        except sqlite3.Error as error:
            self.trash_empty_state.configure(text="Trash is unavailable.")
            self.trash_empty_state.place(
                relx=0.5,
                rely=0.5,
                anchor="center"
            )
            self._show_operation_error("Trash Error", error)
            return

        for item in trashed_items:
            self.trash_tree.insert(
                "",
                "end",
                iid=str(item["id"]),
                image=self.icon_provider.path_icon(item["trash_path"], 24),
                values=(
                    item["item_name"],
                    item["item_type"].title(),
                    item["original_path"],
                    item["trashed_at"],
                    item["trash_path"],
                )
            )
        if trashed_items:
            self.trash_empty_state.place_forget()
        else:
            self.trash_empty_state.configure(text="Trash is empty.")
            self.trash_empty_state.place(
                relx=0.5,
                rely=0.5,
                anchor="center"
            )

    def _poll_search_results(self):
        while True:
            try:
                result = self.search_results.get_nowait()
            except queue.Empty:
                break

            generation, query, items, skipped, error = result
            if (
                generation != self.search_generation
                or self.current_view != "My Files"
            ):
                continue

            if error is not None:
                self.search_in_progress = False
                self.search_error_message = "Search could not be completed."
                self.all_file_items = []
                self._render_file_items(incremental=True)
                self.search_status.configure(text="Search could not be completed.")
                self._set_application_status("Attention", "#B85B52")
                self._show_operation_error("Search Error", error)
                continue

            self.search_in_progress = False
            self.search_error_message = ""
            self.active_search_query = query
            self.search_skipped = skipped
            self.all_file_items = items
            self._render_file_items(incremental=True)
            self._update_search_result_status()
            loading = self.file_render_in_progress
            self._set_application_status(
                "Loading" if loading else "Ready",
                self.colors["accent"] if loading else "#4E9B67"
            )

        self.root.after(100, self._poll_search_results)

    def _poll_directory_load_results(self):
        while True:
            try:
                generation, directory, items, error = (
                    self.directory_load_results.get_nowait()
                )
            except queue.Empty:
                break

            if (
                generation != self.directory_load_generation
                or self.current_view != "My Files"
                or directory != self.current_directory
            ):
                continue

            self.directory_load_in_progress = False
            if error is not None:
                self.all_file_items = []
                self.directory_load_error = True
                self._render_file_items(incremental=True)
                self._set_application_status("Unavailable", "#B85B52")
                if isinstance(error, (OSError, FileOperationError)):
                    self._show_operation_error("Folder Access Failed", error)
                else:
                    self._show_unexpected_error("Folder Access Failed", error)
                continue

            self.directory_load_error = False
            self.all_file_items = items
            self._render_file_items(incremental=True)
            loading = self.file_render_in_progress
            self._set_application_status(
                "Loading" if loading else "Ready",
                self.colors["accent"] if loading else "#4E9B67"
            )

        while True:
            try:
                generation, item_count, total_size = (
                    self.summary_results.get_nowait()
                )
            except queue.Empty:
                break

            if (
                generation == self.summary_generation
                and self.current_view == "My Files"
                and hasattr(self, "directory_summary")
            ):
                self.directory_summary.configure(
                    text=(
                        f"▤  {item_count} item(s) shown  •  "
                        f"{self._format_size(total_size)} file data"
                    )
                )

        self.root.after(75, self._poll_directory_load_results)

    def _search_from_enter(self, event):
        if event.widget is self.search_entry:
            self.start_search()
        return "break"

    def _search_in_background(self, generation, query, directory):
        try:
            items, skipped = self.file_manager.search_items(directory, query)
            error = None
        except (FileOperationError, OSError) as operation_error:
            items = []
            skipped = 0
            error = operation_error
        except Exception as unexpected_error:
            logger.exception("Unexpected search failure")
            items = []
            skipped = 0
            error = unexpected_error

        self.search_results.put((generation, query, items, skipped, error))

    def start_search(self):
        query = "" if self.search_placeholder else self.search_var.get().strip()
        if not query:
            self.clear_search()
            return

        if self.current_view != "My Files":
            self.show_view("My Files")
        self.directory_load_generation += 1
        self.directory_load_in_progress = False
        self.search_generation += 1
        generation = self.search_generation
        directory = self.current_directory
        self.active_search_query = query
        self.search_skipped = 0
        self.search_error_message = ""
        self.search_in_progress = True
        self.directory_load_error = False
        self.all_file_items = []
        self._render_file_items(incremental=True)
        self.search_status.configure(text=f"Searching {directory}...")
        self._set_application_status("Searching", self.colors["accent"])
        threading.Thread(
            target=self._search_in_background,
            args=(generation, query, directory),
            daemon=True,
            name="file-search"
        ).start()

    def clear_search(self):
        self.search_generation += 1
        reload_workspace = self.current_view == "My Files"
        self.search_in_progress = False
        self.active_search_query = ""
        self.search_skipped = 0
        self.search_error_message = ""
        if self.current_view != "My Files":
            self.show_view("My Files")
        if hasattr(self, "search_entry"):
            self.search_entry.delete(0, "end")
            self.search_entry.insert(0, "Search files, folders...")
            self.search_entry.configure(fg=self.colors["muted"])
            self.search_placeholder = True
        if hasattr(self, "search_status"):
            self.search_status.configure(text="")
        if reload_workspace:
            self.load_directory()

    def create_workspace(self):
        workspace = tk.Frame(
            self.view_container,
            bg=self.colors["panel"],
            highlightbackground=self.colors["border"],
            highlightthickness=1
        )
        workspace.pack(fill="both", expand=True)

        path_bar = tk.Frame(workspace, bg=self.colors["panel"])
        path_bar.pack(fill="x", padx=20, pady=(15, 9))
        self.back_button = ttk.Button(
            path_bar,
            text="‹",
            width=3,
            style="Dark.TButton",
            command=self.go_back
        )
        self.back_button.pack(side="left", padx=(0, 3))
        self.forward_button = ttk.Button(
            path_bar,
            text="›",
            width=3,
            style="Dark.TButton",
            command=self.go_forward
        )
        self.forward_button.pack(side="left", padx=3)
        self.up_button = ttk.Button(
            path_bar,
            text="↑",
            width=3,
            style="Dark.TButton",
            command=self.go_up
        )
        self.up_button.pack(side="left", padx=3)
        self._update_directory_navigation_buttons()

        self.directory_label = tk.Label(
            path_bar,
            text="Select a folder to begin",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Segoe UI", 10)
        )
        self.directory_label.pack(side="left", fill="x", expand=True, padx=13)
        ttk.Button(
            path_bar,
            text="Open Folder",
            command=self.open_directory,
            style="Dark.TButton"
        ).pack(side="right", padx=(4, 0))
        ttk.Button(
            path_bar,
            text="Refresh",
            command=self.refresh_file_view,
            style="Dark.TButton"
        ).pack(side="right", padx=4)

        self._create_action_toolbar(workspace)

        filter_bar = tk.Frame(workspace, bg=self.colors["panel"])
        filter_bar.pack(fill="x", padx=22, pady=(0, 4))
        ttk.Label(
            filter_bar,
            text="File type:",
            background=self.colors["panel"],
            foreground=self.colors["muted"]
        ).pack(side="right", padx=(8, 4))
        self.file_type_filter_var = tk.StringVar(
            master=self.root,
            value=self.file_type_filter
        )
        self.file_type_filter_combo = ttk.Combobox(
            filter_bar,
            textvariable=self.file_type_filter_var,
            values=("All types", "Folders", *_FILE_TYPE_FILTERS.keys()),
            state="readonly",
            width=17
        )
        self.file_type_filter_combo.pack(side="right")
        self.file_type_filter_combo.bind(
            "<<ComboboxSelected>>",
            self.apply_file_type_filter
        )

        self.search_status = tk.Label(
            workspace,
            text="",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 9)
        )
        self.search_status.pack(anchor="w", padx=22, pady=(0, 5))

        self.file_listing_frame = tk.Frame(
            workspace,
            bg=self.colors["panel"],
            highlightbackground=self.colors["border"],
            highlightthickness=1
        )
        self.file_listing_frame.pack(fill="both", expand=True, padx=17, pady=4)
        self._create_file_tree(self.file_listing_frame)
        self.file_empty_state = tk.Label(
            self.file_listing_frame,
            text="",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 10)
        )
        self.file_empty_state.place(relx=0.5, rely=0.5, anchor="center")
        self.grid_frame = tk.Frame(
            self.file_listing_frame,
            bg=self.colors["panel"]
        )
        self.grid_frame.pack_forget()

        self.status_bar = tk.Frame(
            workspace,
            bg=self.colors["surface"],
            highlightbackground=self.colors["border"],
            highlightthickness=1
        )
        self.status_bar.pack(fill="x", padx=20, pady=(5, 12))
        self.directory_summary = tk.Label(
            self.status_bar,
            text="",
            bg=self.colors["surface"],
            fg=self.colors["muted"],
            anchor="w",
            font=("Segoe UI", 9)
        )
        self.directory_summary.pack(side="left", padx=10, pady=7)
        self.application_status = tk.Label(
            self.status_bar,
            text="●  Ready",
            bg=self.colors["surface"],
            fg="#4E9B67",
            anchor="e",
            font=("Segoe UI", 9, "bold")
        )
        self.application_status.pack(side="right", padx=12, pady=7)
        self.load_directory()

    def _create_file_tree(self, parent):
        columns = ("name", "type", "size", "modified", "actions", "path")
        tree_frame = tk.Frame(parent, bg=self.colors["panel"])
        tree_frame.pack(fill="both", expand=True)
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        self.file_tree = ttk.Treeview(
            tree_frame,
            columns=columns,
            show="tree headings",
            selectmode="browse"
        )
        self.file_tree.heading(
            "#0",
            text="Name",
            command=lambda: self.sort_file_tree("name")
        )
        self.file_tree.column(
            "#0",
            width=280,
            minwidth=160,
            stretch=True,
            anchor="w"
        )
        for column, heading, width, stretch in (
            ("name", "", 0, False),
            ("type", "Type", 150, False),
            ("size", "Size", 100, False),
            ("modified", "Date Modified", 205, False),
            ("actions", "Actions", 74, False),
            ("path", "", 0, False),
        ):
            self.file_tree.heading(
                column,
                text=heading,
                command=lambda selected=column: self.sort_file_tree(selected)
            )
            self.file_tree.column(
                column,
                width=width,
                stretch=stretch,
                anchor="w"
            )
        self.file_tree.heading("name", text="")
        self.file_tree.column("name", minwidth=0, width=0, stretch=False)
        self.file_tree.column("path", minwidth=0, width=0, stretch=False)
        self.file_tree.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(
            tree_frame,
            orient="vertical",
            command=self.file_tree.yview
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.file_tree.configure(yscrollcommand=scrollbar.set)
        self.file_horizontal_scrollbar = ttk.Scrollbar(
            tree_frame,
            orient="horizontal",
            command=self.file_tree.xview
        )
        self.file_horizontal_scrollbar.grid(
            row=1,
            column=0,
            sticky="ew"
        )
        self.file_tree.configure(
            xscrollcommand=self.file_horizontal_scrollbar.set
        )
        self.file_tree.bind("<Double-1>", self.navigate_into_folder)
        self.file_tree.bind("<Button-3>", self.show_file_context_menu)
        self.file_tree.bind("<Button-1>", self._handle_file_tree_click, add="+")
        self.file_tree.bind(
            "<<TreeviewSelect>>",
            self._handle_file_tree_selection,
            add="+"
        )
        self._bind_file_item_shortcuts(self.file_tree)

    def _file_row_values(self, item):
        try:
            item_stat = item.stat()
            item_type = "Folder" if item.is_dir() else self._get_file_type(item)
            size = "—" if item.is_dir() else self._format_size(item_stat.st_size)
            modified = datetime.fromtimestamp(item_stat.st_mtime).strftime(
                "%b %d, %Y  %I:%M %p"
            )
        except (OSError, ValueError, OverflowError):
            item_type = "Unavailable"
            size = "—"
            modified = "Unavailable"
        return (
            item.name or str(item),
            item_type,
            size,
            modified,
            "•••",
            str(item),
        )

    @staticmethod
    def _get_file_type(item):
        return get_file_type_label(item)

    @staticmethod
    def _filter_items_by_type(items, filter_name):
        if filter_name == "All types":
            return list(items)
        if filter_name == "Folders":
            return [item for item in items if item.is_dir()]

        kind = _FILE_TYPE_FILTERS.get(filter_name)
        if kind is None:
            return list(items)
        return [
            item for item in items
            if not item.is_dir() and get_file_kind(item) == kind
        ]

    def _render_file_items(self, incremental=False):
        self.file_items = self._filter_items_by_type(
            self.all_file_items,
            self.file_type_filter
        )
        if incremental:
            self.file_render_generation += 1
            generation = self.file_render_generation
            if self.file_render_job is not None:
                try:
                    self.root.after_cancel(self.file_render_job)
                except tk.TclError:
                    logger.debug("File render callback already completed")
                self.file_render_job = None

            existing_rows = self.file_tree.get_children()
            if existing_rows:
                self.file_tree.delete(*existing_rows)
            self._reset_grid_frame()
            self.icon_provider.clear_thumbnail_cache()
            self.file_render_in_progress = bool(self.file_items)
            self._update_directory_summary(self.file_items)
            if self.file_items:
                self._render_file_items_batch(generation, 0)
            self._update_file_empty_state()
            return

        self._populate_file_tree(self.file_items)
        if self.view_mode == "grid":
            self._populate_grid(self.file_items)
        self._update_directory_summary(self.file_items)
        self._update_file_empty_state()

    def _render_file_items_batch(self, generation, start_index):
        if (
            generation != self.file_render_generation
            or self.current_view != "My Files"
        ):
            return

        items = self.file_items[start_index:start_index + 20]
        if self.view_mode == "grid":
            for index, item in enumerate(items, start=start_index):
                self._create_grid_card(item, index)
            self._update_grid_card_selection()
        else:
            for item in items:
                self._insert_file_tree_item(item)

        next_index = start_index + len(items)
        if next_index < len(self.file_items):
            self.file_render_job = self.root.after(
                1,
                lambda: self._render_file_items_batch(generation, next_index)
            )
            return

        self.file_render_job = None
        self.file_render_in_progress = False
        self.directory_load_in_progress = False
        self._update_file_empty_state()
        if not self.search_in_progress:
            self._set_application_status("Ready", "#4E9B67")

    def apply_file_type_filter(self, _event=None):
        self.file_type_filter = self.file_type_filter_var.get()
        self._render_file_items(incremental=True)
        if self.active_search_query and not self.search_in_progress:
            self._update_search_result_status()

    def _update_file_empty_state(self):
        if not hasattr(self, "file_empty_state"):
            return
        if self.file_items:
            self.file_empty_state.place_forget()
            return
        if self.search_in_progress:
            message = "Searching..."
        elif self.directory_load_in_progress or self.file_render_in_progress:
            message = "Loading folder contents..."
        elif self.search_error_message:
            message = self.search_error_message
        elif self.directory_load_error:
            message = "This folder could not be loaded."
        elif self.all_file_items:
            message = "No items match this file type."
        elif self.active_search_query:
            message = f'No results found for "{self.active_search_query}".'
        else:
            message = "This folder is empty."
        self.file_empty_state.configure(text=message)
        self.file_empty_state.place(relx=0.5, rely=0.5, anchor="center")

    def _update_search_result_status(self):
        if not self.active_search_query or not hasattr(self, "search_status"):
            return
        message = (
            f'{len(self.file_items)} result(s) for '
            f'"{self.active_search_query}".'
        )
        if self.search_skipped:
            message += (
                f" Skipped {self.search_skipped} inaccessible location(s)."
            )
        self.search_status.configure(text=message)

    def _set_application_status(self, message, color):
        if hasattr(self, "application_status"):
            self.application_status.configure(
                text=f"●  {message}",
                fg=color
            )

    def _populate_file_tree(self, items):
        existing_rows = self.file_tree.get_children()
        if existing_rows:
            self.file_tree.delete(*existing_rows)
        self.icon_provider.clear_thumbnail_cache()
        for item in items:
            self._insert_file_tree_item(item)

    def _insert_file_tree_item(self, item):
        self.file_tree.insert(
            "",
            "end",
            iid=str(item),
            text=item.name or str(item),
            image=self.icon_provider.path_icon(item, 24),
            values=self._file_row_values(item)
        )

    def _populate_grid(self, items):
        if not hasattr(self, "grid_frame"):
            return
        self._reset_grid_frame()

        for index, item in enumerate(items):
            self._create_grid_card(item, index)
        self._update_grid_card_selection()

    def _reset_grid_frame(self):
        parent = self.grid_frame.master
        self.grid_frame.destroy()
        self.grid_frame = tk.Frame(parent, bg=self.colors["panel"])
        self.grid_cards = {}
        if self.view_mode == "grid":
            self.grid_frame.pack(fill="both", expand=True)
        else:
            self.grid_frame.pack_forget()

    def _create_grid_card(self, item, index):
        card = tk.Frame(
            self.grid_frame,
            bg=self.colors["panel"],
            highlightbackground=self.colors["border"],
            highlightthickness=1
        )
        card.grid(
            row=index // 4,
            column=index % 4,
            sticky="nsew",
            padx=7,
            pady=7
        )
        self.grid_frame.grid_columnconfigure(index % 4, weight=1)
        button = tk.Button(
            card,
            text=item.name,
            image=self.icon_provider.path_icon(item, 40),
            compound="top",
            command=lambda path=item: self.select_file_item(path),
            bg=self.colors["panel"],
            fg=self.colors["text"],
            activebackground=self.colors["selected"],
            activeforeground=self.colors["text"],
            relief="flat",
            bd=0,
            wraplength=145,
            justify="center",
            font=("Segoe UI", 10),
            cursor="hand2",
            padx=12,
            pady=18
        )
        button.pack(fill="both", expand=True)
        self.grid_cards[str(item)] = (card, button)
        self._bind_file_item_shortcuts(button, open_on_return=False)
        button.bind(
            "<Double-Button-1>",
            lambda _event, path=item: self.open_file_item(path)
        )
        button.bind(
            "<Return>",
            lambda _event, path=item: self.open_file_item(path),
            add="+"
        )

    def _bind_file_item_shortcuts(self, widget, open_on_return=True):
        if open_on_return:
            widget.bind("<Return>", self.open_selected_item, add="+")
        widget.bind("<Delete>", self._trash_shortcut, add="+")
        widget.bind("<Control-c>", self._copy_shortcut, add="+")
        widget.bind("<Control-x>", self._cut_shortcut, add="+")
        widget.bind("<Control-v>", self._paste_shortcut, add="+")

    def _handle_file_tree_selection(self, _event=None):
        selected = self.file_tree.selection()
        self.selected_item_path = Path(selected[0]) if selected else None
        self._update_grid_card_selection()

    def _update_grid_card_selection(self):
        selected_path = getattr(self, "selected_item_path", None)
        for item_path, (card, button) in getattr(
            self,
            "grid_cards",
            {}
        ).items():
            selected = (
                selected_path is not None
                and str(selected_path) == item_path
            )
            background = (
                self.colors["selected"] if selected else self.colors["panel"]
            )
            card.configure(
                bg=background,
                highlightbackground=(
                    self.colors["accent"] if selected else self.colors["border"]
                ),
                highlightthickness=2 if selected else 1
            )
            button.configure(
                bg=background,
                activebackground=self.colors["selected"]
            )

    def _trash_shortcut(self, _event=None):
        self.trash_selected_item()
        return "break"

    def _copy_shortcut(self, _event=None):
        self.copy_to_clipboard()
        return "break"

    def _cut_shortcut(self, _event=None):
        self.cut_selected_item()
        return "break"

    def _paste_shortcut(self, _event=None):
        self.paste_clipboard_item()
        return "break"

    def _update_directory_summary(self, items):
        if not hasattr(self, "directory_summary"):
            return
        self.directory_summary.configure(
            text=(
                f"▤  {len(items)} item(s) shown  •  "
                "Calculating size..."
            )
        )
        self.summary_generation += 1
        generation = self.summary_generation
        threading.Thread(
            target=self._calculate_directory_summary,
            args=(generation, tuple(items)),
            daemon=True,
            name="directory-summary"
        ).start()

    def _calculate_directory_summary(self, generation, items):
        total_size = 0
        for item in items:
            try:
                if item.is_file():
                    total_size += item.stat().st_size
            except OSError:
                logger.warning("Could not read item size for %s", item)
        self.summary_results.put((generation, len(items), total_size))

    def select_file_item(self, item):
        item_path = str(item)
        if self.file_tree.exists(item_path):
            self.file_tree.selection_set(item_path)
            self.file_tree.focus(item_path)
        self.selected_item_path = Path(item)
        self._update_grid_card_selection()

    def open_file_item(self, item):
        item = Path(item)
        if item.is_dir():
            self.navigate_to_directory(item)
            return

        try:
            if os.name == "nt":
                os.startfile(str(item))
            else:
                webbrowser.open(item.resolve().as_uri())
        except (OSError, tk.TclError) as error:
            self._show_operation_error("Open Item Failed", error)
            return

        self._record_activity("OPEN_FILE", item)

    def toggle_file_view(self, mode):
        if mode not in {"list", "grid"}:
            return
        self.view_mode = mode
        if mode == "grid":
            self.file_tree.master.pack_forget()
            self.grid_frame.pack(fill="both", expand=True)
        else:
            self.grid_frame.pack_forget()
            self.file_tree.master.pack(fill="both", expand=True)
        self._render_file_items(incremental=True)
        self._update_file_view_buttons()

    def _update_file_view_buttons(self):
        if not hasattr(self, "list_view_button"):
            return
        self.list_view_button.configure(
            style=(
                "Accent.TButton"
                if self.view_mode == "list"
                else "Dark.TButton"
            )
        )
        self.grid_view_button.configure(
            style=(
                "Accent.TButton"
                if self.view_mode == "grid"
                else "Dark.TButton"
            )
        )

    def sort_file_tree(self, column):
        if column in {"actions", "path"}:
            return
        if column not in {"name", "type", "size", "modified"}:
            return

        reverse = self._sort_reverse.get(column, False)

        def sort_value(item):
            if column == "name":
                return item.name.casefold()
            if column == "type":
                return self._get_file_type(item).casefold()
            try:
                item_stat = item.stat()
            except OSError:
                return -1
            if column == "size":
                return -1 if item.is_dir() else item_stat.st_size
            return item_stat.st_mtime

        directories = [item for item in self.all_file_items if item.is_dir()]
        files = [item for item in self.all_file_items if not item.is_dir()]
        self.all_file_items = (
            sorted(directories, key=sort_value, reverse=reverse)
            + sorted(files, key=sort_value, reverse=reverse)
        )
        self._sort_reverse[column] = not reverse
        self._render_file_items()

    def _handle_file_tree_click(self, event):
        if self.file_tree.identify_region(event.x, event.y) != "cell":
            return
        if self.file_tree.identify_column(event.x) != "#5":
            return
        row_id = self.file_tree.identify_row(event.y)
        if not row_id:
            return
        self.file_tree.selection_set(row_id)
        self.file_tree.focus(row_id)
        self.show_file_context_menu(event)
        return "break"

    def show_file_context_menu(self, event):
        row_id = self.file_tree.identify_row(event.y)
        if not row_id:
            return
        self.file_tree.selection_set(row_id)
        self.file_tree.focus(row_id)
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Open", command=self.open_selected_item)
        menu.add_command(label="Properties", command=self.show_file_information)
        menu.add_separator()
        menu.add_command(label="Cut", command=self.cut_selected_item)
        menu.add_command(label="Copy", command=self.copy_to_clipboard)
        menu.add_command(label="Rename", command=self.rename_selected_item)
        menu.add_command(label="Move to Trash", command=self.trash_selected_item)
        menu.add_separator()
        menu.add_command(
            label="Add / remove Favourite",
            command=self.toggle_selected_favorite
        )
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def open_selected_item(self):
        item = self.get_selected_item()
        if item is not None:
            self.open_file_item(item)

    def create_recent_files_view(self):
        items = []
        seen = set()
        empty_message = "No recently opened files."
        try:
            for activity in self.database.get_recent_activities(200):
                if activity["action"] != "OPEN_FILE":
                    continue
                path = Path(activity["item_path"])
                key = str(path).casefold()
                if key not in seen and path.is_file():
                    items.append(path)
                    seen.add(key)
        except sqlite3.Error as error:
            empty_message = "Recent files are unavailable."
            self._show_operation_error("Recent Files", error)
        self._create_item_list_view(
            "RECENT FILES",
            items,
            empty_message
        )

    def create_favorites_view(self):
        items = []
        empty_message = "No favourites have been added."
        try:
            items = [
                Path(favorite["path"])
                for favorite in self.database.get_favorites()
                if Path(favorite["path"]).exists()
            ]
        except sqlite3.Error as error:
            empty_message = "Favourites are unavailable."
            self._show_operation_error("Favourites", error)
        self._create_item_list_view(
            "FAVOURITES",
            items,
            empty_message
        )

    def _create_item_list_view(
        self,
        title,
        items,
        empty_message="No items to display."
    ):
        panel = tk.Frame(self.view_container, bg=self.colors["panel"])
        panel.pack(fill="both", expand=True)
        header = tk.Frame(panel, bg=self.colors["panel"])
        header.pack(fill="x", padx=22, pady=(18, 12))
        tk.Label(
            header,
            text=title,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Segoe UI", 14, "bold")
        ).pack(side="left")
        ttk.Button(
            header,
            text="Refresh",
            command=self.refresh_file_view,
            style="Dark.TButton"
        ).pack(side="right")
        listing = tk.Frame(panel, bg=self.colors["panel"])
        listing.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        self._create_file_tree(listing)
        self.file_items = items
        self._populate_file_tree(items)
        if not items:
            self._create_centered_empty_state(
                listing,
                empty_message
            )

    def refresh_file_view(self):
        if self.current_view == "Home":
            self.show_view("Home")
        elif self.current_view == "Overview":
            self.show_view("Overview")
        elif self.current_view == "Recent Activity":
            self.show_view("Recent Activity")
        elif self.current_view == "Favorites":
            self.show_view("Favorites")
        elif self.current_view == "Recent Files":
            self.show_view("Recent Files")
        elif self.current_view == "My Files":
            if getattr(self, "active_search_query", ""):
                self.start_search()
            else:
                self.load_directory()
        elif self.current_view == "Trash":
            self.refresh_trash_view()
        else:
            self.show_view("My Files")

    def navigate_to_directory(self, directory, add_to_history=True):
        try:
            destination = Path(directory).expanduser().resolve(strict=True)
            if not destination.is_dir():
                raise NotADirectoryError(
                    "The selected location is not a folder."
                )
        except (OSError, ValueError) as error:
            self._show_operation_error("Open Folder Failed", error)
            return False

        if add_to_history:
            del self.directory_history[self.history_index + 1:]
            self.directory_history.append(destination)
            self.history_index = len(self.directory_history) - 1
        self.current_directory = destination
        if self.current_view != "My Files":
            self.show_view("My Files")
        else:
            self.load_directory()
        self._update_directory_navigation_buttons()
        self._update_sidebar_directory_buttons()
        self._record_activity("OPEN_FOLDER", destination)
        return True

    def _update_directory_navigation_buttons(self):
        if getattr(self, "current_view", "My Files") != "My Files":
            return
        buttons = (
            getattr(self, "back_button", None),
            getattr(self, "forward_button", None),
            getattr(self, "up_button", None),
        )
        if not all(self._widget_exists(button) for button in buttons):
            return
        back_button, forward_button, up_button = buttons
        back_button.configure(
            state="normal" if self.history_index > 0 else "disabled"
        )
        forward_button.configure(
            state=(
                "normal"
                if self.history_index < len(self.directory_history) - 1
                else "disabled"
            )
        )
        up_button.configure(
            state=(
                "normal"
                if self.current_directory.parent != self.current_directory
                else "disabled"
            )
        )

    def go_back(self):
        if self.history_index <= 0:
            return
        target_index = self.history_index - 1
        if self.navigate_to_directory(
            self.directory_history[target_index],
            add_to_history=False
        ):
            self.history_index = target_index
            self._update_directory_navigation_buttons()

    def go_forward(self):
        if self.history_index >= len(self.directory_history) - 1:
            return
        target_index = self.history_index + 1
        if self.navigate_to_directory(
            self.directory_history[target_index],
            add_to_history=False
        ):
            self.history_index = target_index
            self._update_directory_navigation_buttons()

    def go_up(self):
        parent = self.current_directory.parent
        if parent != self.current_directory:
            self.navigate_to_directory(parent)

    def cut_selected_item(self):
        item = self.get_selected_item()
        if item is None:
            return
        self.clipboard_item = item
        self.clipboard_mode = "move"
        messagebox.showinfo(
            "Cut",
            f"Ready to move '{item.name}'. Choose a destination and select Paste.",
            parent=self.root
        )

    def copy_to_clipboard(self):
        item = self.get_selected_item()
        if item is None:
            return
        self.clipboard_item = item
        self.clipboard_mode = "copy"
        messagebox.showinfo(
            "Copy",
            f"'{item.name}' is ready to paste.",
            parent=self.root
        )

    def paste_clipboard_item(self):
        if self.clipboard_item is None or self.clipboard_mode is None:
            messagebox.showwarning(
                "Paste",
                "Cut or copy a file or folder first.",
                parent=self.root
            )
            return

        destination_directory = self._get_action_destination_directory()
        try:
            if (
                not self.clipboard_item.exists()
                and not self.clipboard_item.is_symlink()
            ):
                raise FileNotFoundError("The copied item no longer exists.")
            if self.clipboard_mode == "move":
                result = self.file_manager.move_item(
                    self.clipboard_item,
                    destination_directory
                )
                action = "MOVE"
            else:
                result = self.file_manager.copy_item(
                    self.clipboard_item,
                    destination_directory
                )
                action = "COPY"
            self._record_activity(action, result)
            self.clipboard_item = None
            self.clipboard_mode = None
            self.refresh_file_view()
            messagebox.showinfo(
                "Paste Successful",
                f"Item pasted to:\n{result}",
                parent=self.root
            )
        except (FileOperationError, OSError, sqlite3.Error) as error:
            self._show_operation_error("Paste Failed", error)
        except Exception as error:
            self._show_unexpected_error("Paste Failed", error)

    def share_selected_item(self):
        item = self.get_selected_item()
        if item is None:
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(str(item.resolve()))
            self.root.update()
        except tk.TclError as error:
            self._show_operation_error("Share Failed", error)
            return
        messagebox.showinfo(
            "Share",
            "The item path has been copied to the clipboard.",
            parent=self.root
        )

    def toggle_selected_favorite(self):
        item = self.get_selected_item()
        if item is None:
            return
        try:
            if self.database.is_favorite(item):
                removed = self.database.remove_favorite(item)
                message = (
                    f"'{item.name}' removed from Favourites."
                    if removed
                    else f"'{item.name}' was already removed from Favourites."
                )
            else:
                added = self.database.add_favorite(item)
                message = (
                    f"'{item.name}' added to Favourites."
                    if added
                    else f"'{item.name}' is already in Favourites."
                )
            if self.current_view == "Favorites":
                self.show_view("Favorites")
            messagebox.showinfo("Favourites", message, parent=self.root)
        except (OSError, sqlite3.Error, ValueError) as error:
            self._show_operation_error("Favourites Failed", error)

    def create_new_folder(self):
        folder_name = simpledialog.askstring(
            "New Folder",
            "Enter the folder name:",
            parent=self.root
        )

        if not folder_name:
            return

        try:
            new_folder = self.file_manager.create_folder(
                self._get_action_destination_directory(),
                folder_name
            )

            self._record_activity("CREATE_FOLDER", new_folder)
            self.refresh_file_view()

            messagebox.showinfo(
                "Success",
                f"Folder '{folder_name}' created successfully.",
                parent=self.root
            )

        except (FileOperationError, OSError, sqlite3.Error) as error:
            self._show_operation_error("Create Folder Failed", error)
        except Exception as error:
            self._show_unexpected_error("Create Folder Failed", error)

    def create_new_file(self):
        file_name = simpledialog.askstring(
            "New File",
            "Enter the file name (e.g. notes.txt):",
            parent=self.root
        )

        if not file_name:
            return

        try:
            new_file = self.file_manager.create_file(
                self._get_action_destination_directory(),
                file_name
            )

            self._record_activity("CREATE_FILE", new_file)
            self.refresh_file_view()

            messagebox.showinfo(
                "Success",
                f"File '{file_name}' created successfully.",
                parent=self.root
            )

        except (FileOperationError, OSError, sqlite3.Error) as error:
            self._show_operation_error("Create File Failed", error)
        except Exception as error:
            self._show_unexpected_error("Create File Failed", error)

    def get_selected_item(self):
        """Return the full path of the selected file or folder."""

        if getattr(self, "current_view", None) == "Home":
            tree = self.home_tree
        else:
            tree = self.file_tree

        selected = tree.selection()

        if not selected:
            messagebox.showwarning(
                "No Selection",
                "Please select a file or folder first.",
                parent=self.root
            )
            return None

        values = tree.item(selected[0], "values")

        if not values or len(values) < 3:
            messagebox.showerror(
                "Selection Error",
                "Unable to identify the selected item.",
                parent=self.root
            )
            return None

        if getattr(self, "current_view", None) == "Home":
            source = Path(values[2])
        elif len(values) >= 6:
            source = Path(values[5])
        else:
            name, _, location = values[:3]
            source = Path(location) / name

        if not source.exists() and not source.is_symlink():
            messagebox.showerror(
                "Item Not Found",
                "The selected item no longer exists.",
                parent=self.root
            )
            self.refresh_file_view()
            return None

        return source

    def _get_action_destination_directory(self):
        if getattr(self, "current_view", None) == "Home":
            selected = self.home_tree.selection()
            if selected:
                values = self.home_tree.item(selected[0], "values")
                if values and len(values) >= 3:
                    item_path = Path(values[2])
                    return item_path if item_path.is_dir() else item_path.parent
        return self.current_directory

    def show_file_information(self):
        source = self.get_selected_item()
        if source is None:
            return

        try:
            info = self.file_manager.get_item_info(source)
            size = self._format_size(info["size_bytes"])
            if info["size_incomplete"]:
                size += " (partial; some contents could not be read)"

            details = (
                f"Name: {info['name']}\n"
                f"Type: {info['file_type']}\n"
                f"Extension: {info['extension']}\n"
                f"Full path: {info['path']}\n"
                f"Size: {size}\n"
                f"Last modified: {self._format_timestamp(info['modified_at'])}\n"
                f"Created: {self._format_timestamp(info['created_at'])}"
            )
            messagebox.showinfo(
                "Item Information",
                details,
                parent=self.root
            )
        except (OSError, ValueError, OverflowError) as error:
            self._show_operation_error("Information Unavailable", error)
        except Exception as error:
            self._show_unexpected_error("Information Unavailable", error)

    @staticmethod
    def _format_size(size_bytes):
        size = float(size_bytes)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if size < 1024 or unit == "TB":
                return f"{size:.0f} {unit}" if unit == "B" else f"{size:.2f} {unit}"
            size /= 1024

    @staticmethod
    def _format_timestamp(timestamp):
        if timestamp is None:
            return "Unavailable"
        try:
            return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
        except (OSError, OverflowError, ValueError):
            return "Unavailable"

    def _show_operation_error(self, title, error):
        logger.warning("%s: %s", title, error)
        if isinstance(error, PermissionError):
            message = "Access was denied. Check the folder permissions and try again."
        elif isinstance(error, FileNotFoundError):
            message = "The selected file or folder could not be found."
        elif isinstance(error, FileExistsError):
            message = "An item already exists at the selected location."
        elif isinstance(error, sqlite3.Error):
            message = "Application data could not be saved or retrieved. Please retry."
        elif isinstance(error, (FileOperationError, ValueError)):
            message = str(error)
        elif isinstance(error, OSError):
            message = str(error) or "The file operation could not be completed."
        else:
            message = "The operation could not be completed."

        messagebox.showerror(title, message, parent=self.root)

    def _record_activity(self, action, item_path):
        try:
            self.database.log_activity(action, item_path)
        except sqlite3.Error:
            logger.exception(
                "The %s operation succeeded, but its activity could not be recorded.",
                action
            )
            messagebox.showwarning(
                "Activity Not Recorded",
                "The file operation completed, but its activity could not be saved.",
                parent=self.root
            )

    def _show_unexpected_error(self, title, error):
        logger.exception(
            "%s failed unexpectedly: %s",
            title,
            error,
            exc_info=True
        )
        messagebox.showerror(
            title,
            "An unexpected error occurred. Please try again.",
            parent=self.root
        )

    def rename_selected_item(self):
        """Rename the selected file or folder."""

        source = self.get_selected_item()

        if source is None:
            return

        new_name = simpledialog.askstring(
            "Rename Item",
            "Enter the new name:",
            initialvalue=source.name,
            parent=self.root
        )

        if new_name is None:
            return

        try:
            renamed = self.file_manager.rename_item(
                source,
                new_name
            )

            self._record_activity(
                "RENAME",
                renamed
            )

            self.refresh_file_view()

            messagebox.showinfo(
                "Rename Successful",
                f"Item renamed to:\n{renamed.name}",
                parent=self.root
            )

        except (FileOperationError, OSError, sqlite3.Error) as error:
            self._show_operation_error("Rename Failed", error)
        except Exception as error:
            self._show_unexpected_error("Rename Failed", error)

    def copy_selected_item(self):
        """Copy the selected file or folder."""

        source = self.get_selected_item()

        if source is None:
            return

        destination = filedialog.askdirectory(
            title="Choose Destination Folder",
            mustexist=True,
            parent=self.root
        )

        if not destination:
            return

        try:
            destination_path = Path(destination).resolve()

            if source.resolve() == destination_path:
                raise FileOperationError(
                    "Choose a different destination folder."
                )

            copied = self.file_manager.copy_item(
                source,
                destination_path
            )

            self._record_activity(
                "COPY",
                copied
            )

            if destination_path == self.current_directory.resolve():
                self.refresh_file_view()

            messagebox.showinfo(
                "Copy Successful",
                f"Item copied to:\n{copied}",
                parent=self.root
            )

        except (FileOperationError, OSError, sqlite3.Error) as error:
            self._show_operation_error("Copy Failed", error)
        except Exception as error:
            self._show_unexpected_error("Copy Failed", error)

    def move_selected_item(self):
        """Move the selected file or folder."""

        source = self.get_selected_item()

        if source is None:
            return

        destination = filedialog.askdirectory(
            title="Choose Destination Folder",
            mustexist=True,
            parent=self.root
        )

        if not destination:
            return

        try:
            destination_path = Path(destination).resolve()

            if source.resolve() == destination_path:
                raise FileOperationError(
                    "Choose a different destination folder."
                )

            moved = self.file_manager.move_item(
                source,
                destination_path
            )

            self._record_activity(
                "MOVE",
                moved
            )

            self.refresh_file_view()

            messagebox.showinfo(
                "Move Successful",
                f"Item moved to:\n{moved}",
                parent=self.root
            )

        except (FileOperationError, OSError, sqlite3.Error) as error:
            self._show_operation_error("Move Failed", error)
        except Exception as error:
            self._show_unexpected_error("Move Failed", error)

    def trash_selected_item(self):
        """Move the selected item into application Trash."""

        selected_path = self.get_selected_item()

        if not selected_path:
            return

        confirm = messagebox.askyesno(
            "Move to Trash",
            f"Are you sure you want to move this item to Trash?\n\n"
            f"{selected_path.name}",
            parent=self.root
        )

        if not confirm:
            return

        item_info = None
        try:
            item_info = self.trash_manager.trash_item(selected_path)
            self.database.record_trash_item(item_info)
        except Exception as error:
            if item_info is not None:
                try:
                    self.trash_manager.restore_item(
                        item_info["trash_path"],
                        item_info["original_path"]
                    )
                except Exception as rollback_error:
                    logger.exception(
                        "Could not roll back failed Trash record for %s",
                        item_info["trash_path"]
                    )
                    messagebox.showerror(
                        "Trash Error",
                        "The item was moved, but its Trash record could not be "
                        "saved or rolled back. It remains at:\n"
                        f"{item_info['trash_path']}\n\n"
                        f"Rollback error: {rollback_error}",
                        parent=self.root
                    )
                    return

            if isinstance(error, (OSError, ValueError, sqlite3.Error)):
                self._show_operation_error("Trash Error", error)
            else:
                self._show_unexpected_error("Trash Error", error)
            return

        self.refresh_file_view()
        messagebox.showinfo(
            "Trash",
            f"{item_info['item_name']} moved to Trash successfully.",
            parent=self.root
        )

    def get_trashed_items(self):
        """Retrieve all items currently recorded in Trash."""

        return self.database.get_trash_items()

    def restore_selected_item(self):
        selected = self.trash_tree.selection()
        if not selected:
            messagebox.showwarning(
                "No Selection",
                "Select a trashed item to restore.",
                parent=self.root
            )
            return

        values = self.trash_tree.item(selected[0], "values")
        if not values or len(values) < 5:
            messagebox.showerror(
                "Selection Error",
                "Unable to identify the selected Trash item.",
                parent=self.root
            )
            return

        item_name, _, original_path, _, trash_path = values
        if not messagebox.askyesno(
            "Restore Item",
            f"Restore '{item_name}' to its original location?",
            parent=self.root
        ):
            return

        restored_path = None
        try:
            restored_path = self.trash_manager.restore_item(
                trash_path,
                original_path
            )
            self.database.record_restoration(trash_path, restored_path)
        except Exception as error:
            if restored_path is not None:
                try:
                    self.trash_manager.return_to_trash(
                        restored_path,
                        trash_path
                    )
                except Exception as rollback_error:
                    logger.exception(
                        "Could not roll back restoration for %s",
                        trash_path
                    )
                    messagebox.showerror(
                        "Restore Error",
                        "The item was restored, but the Trash record could "
                        "not be removed and rollback failed.\n\n"
                        f"Restored location: {restored_path}\n"
                        f"Rollback error: {rollback_error}",
                        parent=self.root
                    )
                    return

            if isinstance(error, (OSError, ValueError, sqlite3.Error)):
                self._show_operation_error("Restore Failed", error)
            else:
                self._show_unexpected_error("Restore Failed", error)
            return

        self.refresh_trash_view()
        messagebox.showinfo(
            "Restore Successful",
            f"'{item_name}' restored to:\n{restored_path}",
            parent=self.root
        )

    def permanently_delete_selected_item(self):
        selected = self.trash_tree.selection()
        if not selected:
            messagebox.showwarning(
                "No Selection",
                "Select a trashed item to delete permanently.",
                parent=self.root
            )
            return

        values = self.trash_tree.item(selected[0], "values")
        if not values or len(values) < 5:
            messagebox.showerror(
                "Selection Error",
                "Unable to identify the selected Trash item.",
                parent=self.root
            )
            return

        item_name, _, original_path, _, trash_path = values
        if not messagebox.askyesno(
            "Delete Permanently",
            f"Permanently delete '{item_name}'?\n\n"
            "This cannot be undone.",
            parent=self.root
        ):
            return

        removed_record = None
        try:
            removed_record = self.database.remove_trash_item(trash_path)
            self.trash_manager.permanently_delete_item(trash_path)
        except Exception as error:
            if removed_record is not None:
                try:
                    self.database.add_trash_item(removed_record)
                except Exception as rollback_error:
                    logger.exception(
                        "Could not restore the Trash record after failed deletion"
                    )
                    messagebox.showerror(
                        "Permanent Delete Error",
                        "The item could not be deleted and its Trash record "
                        "could not be restored.\n\n"
                        f"Item location: {trash_path}\n"
                        f"Recovery error: {rollback_error}",
                        parent=self.root
                    )
                    return

            if isinstance(error, (OSError, ValueError, sqlite3.Error)):
                self._show_operation_error("Permanent Delete Failed", error)
            else:
                self._show_unexpected_error("Permanent Delete Failed", error)
            return

        self._record_activity("PERMANENT_DELETE", original_path)
        self.refresh_trash_view()
        messagebox.showinfo(
            "Permanent Delete",
            f"'{item_name}' was permanently deleted.",
            parent=self.root
        )

    def open_directory(self):
        selected = filedialog.askdirectory(
            title="Choose a folder to explore",
            mustexist=True,
            parent=self.root
        )

        if selected:
            self.navigate_to_directory(selected)

    def load_directory(self):
        self.search_generation += 1
        self.search_in_progress = False
        self.active_search_query = ""
        self.search_skipped = 0
        self.search_error_message = ""
        self.directory_load_error = False
        self.directory_load_generation += 1
        generation = self.directory_load_generation
        directory = self.current_directory
        self.directory_load_in_progress = True
        self._set_application_status("Loading", self.colors["accent"])
        if hasattr(self, "search_status"):
            self.search_status.configure(text="")

        try:
            self.directory_label.configure(
                text=f"This PC   ›   {directory}"
            )
            self.all_file_items = []
            self._render_file_items(incremental=True)
            threading.Thread(
                target=self._list_directory_in_background,
                args=(generation, directory),
                daemon=True,
                name="directory-listing"
            ).start()
        except (OSError, tk.TclError) as error:
            self.directory_load_in_progress = False
            self.directory_load_error = True
            self._render_file_items(incremental=True)
            self._set_application_status("Unavailable", "#B85B52")
            self._show_operation_error("Folder Access Failed", error)

    def _list_directory_in_background(self, generation, directory):
        try:
            items = self.file_manager.list_directory(directory)
            error = None
        except (OSError, FileOperationError) as operation_error:
            items = []
            error = operation_error
        except Exception as unexpected_error:
            logger.exception("Unexpected directory listing failure")
            items = []
            error = unexpected_error
        self.directory_load_results.put((generation, directory, items, error))

    def navigate_into_folder(self, _event):
        row_id = self.file_tree.identify_row(_event.y)
        if not row_id:
            return
        self.file_tree.selection_set(row_id)
        self.file_tree.focus(row_id)
        self.selected_item_path = Path(row_id)
        values = self.file_tree.item(row_id, "values")
        if not values or len(values) < 2:
            return
        item_type = values[1]

        item_path = Path(values[5]) if len(values) >= 6 else (
            Path(values[2]) / values[0]
        )
        if item_type == "Folder":
            try:
                if self.active_search_query:
                    self.clear_search()
                self.navigate_to_directory(item_path)
            except (OSError, ValueError) as error:
                self._show_operation_error("Open Folder Failed", error)
        else:
            self.open_file_item(item_path)


def launch_application():
    root = tk.Tk()
    try:
        FileManagerWindow(root)
    except sqlite3.Error:
        logger.exception("Application database initialization failed")
        messagebox.showerror(
            "Startup Failed",
            "The application database could not be opened or initialized. "
            "Check the database path and permissions.",
            parent=root
        )
        root.destroy()
        return
    except OSError:
        logger.exception("Application storage initialization failed")
        messagebox.showerror(
            "Startup Failed",
            "Application storage could not be initialized. "
            "Check the configured paths and permissions.",
            parent=root
        )
        root.destroy()
        return
    root.mainloop()


if __name__ == "__main__":
    launch_application()
