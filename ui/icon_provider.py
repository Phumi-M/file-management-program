from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk

from core.file_types import get_file_kind


class IconProvider:
    def __init__(self, master):
        self.master = master
        self._cache = {}

    def path_icon(self, path, size=24):
        path = Path(path)
        try:
            is_directory = path.is_dir()
        except OSError:
            is_directory = False

        if is_directory:
            return self.folder_icon(path, size)

        kind = self._file_kind(path)
        if kind == "image":
            try:
                stat = path.stat()
                cache_key = ("image", str(path.resolve()), stat.st_mtime_ns, size)
            except (OSError, ValueError):
                cache_key = ("image", str(path), size)
        else:
            cache_key = ("file", kind, size)

        if cache_key not in self._cache:
            image = self._image_thumbnail(path, size) if kind == "image" else None
            if image is None:
                image = self._draw_file_icon(kind, size)
            self._cache[cache_key] = ImageTk.PhotoImage(image, master=self.master)
        return self._cache[cache_key]

    def folder_icon(self, path, size=24):
        kind = self._folder_kind(Path(path))
        cache_key = ("folder", kind, size)
        if cache_key not in self._cache:
            image = self._draw_folder_icon(kind, size)
            self._cache[cache_key] = ImageTk.PhotoImage(image, master=self.master)
        return self._cache[cache_key]

    def special_icon(self, kind, size=24):
        cache_key = ("folder", kind, size)
        if cache_key not in self._cache:
            image = self._draw_folder_icon(kind, size)
            self._cache[cache_key] = ImageTk.PhotoImage(image, master=self.master)
        return self._cache[cache_key]

    def clear_thumbnail_cache(self):
        for key in tuple(self._cache):
            if key[0] == "image":
                del self._cache[key]

    @classmethod
    def _file_kind(cls, path):
        return get_file_kind(path)

    @staticmethod
    def _folder_kind(path):
        name = path.name.casefold().replace(" ", "").replace("_", "")
        if name in {"desktop"}:
            return "desktop"
        if name in {"music", "audio"}:
            return "music"
        if name in {"pictures", "picture", "images", "image", "photos", "photo"}:
            return "pictures"
        if name in {"downloads", "download"}:
            return "downloads"
        if name in {"documents", "document"}:
            return "documents"
        if name in {"videos", "video", "movies", "movie"}:
            return "videos"
        if name in {"trash", "recyclebin"}:
            return "trash"
        return "folder"

    @staticmethod
    def _font(size, bold=False):
        candidates = (
            ("segoeuib.ttf" if bold else "segoeui.ttf"),
            ("arialbd.ttf" if bold else "arial.ttf"),
            ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),
        )
        for font_name in candidates:
            try:
                return ImageFont.truetype(font_name, size)
            except OSError:
                continue
        return ImageFont.load_default()

    @classmethod
    def _draw_file_icon(cls, kind, size):
        canvas = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)
        draw.rounded_rectangle((13, 4, 51, 60), radius=5, fill="#F7F8FA", outline="#C7CBD1", width=2)
        draw.polygon(((39, 4), (51, 16), (39, 16)), fill="#DDE1E6")
        draw.line((39, 4, 39, 16, 51, 16), fill="#C7CBD1", width=2)

        badges = {
            "pdf": ("#D84A4A", "PDF"),
            "word": ("#2765B0", "W"),
            "excel": ("#218653", "X"),
            "powerpoint": ("#D96A2B", "P"),
            "image": ("#55A579", "IMG"),
            "text": ("#64748B", "TXT"),
            "audio": ("#8761B2", "♪"),
            "video": ("#C74E58", "▶"),
            "archive": ("#8B6B42", "ZIP"),
            "file": ("#6C7785", ""),
        }
        color, label = badges[kind]
        draw.rounded_rectangle((5, 33, 59, 59), radius=5, fill=color)
        if label:
            font_size = 23 if len(label) == 1 else 14
            font = cls._font(font_size, bold=True)
            bounds = draw.textbbox((0, 0), label, font=font)
            label_width = bounds[2] - bounds[0]
            label_height = bounds[3] - bounds[1]
            draw.text(
                ((64 - label_width) / 2, 45 - label_height / 2 - bounds[1]),
                label,
                font=font,
                fill="#FFFFFF"
            )
        else:
            draw.line((23, 25, 41, 25), fill="#AEB5BD", width=2)
            draw.line((23, 30, 35, 30), fill="#AEB5BD", width=2)
        return canvas.resize((size, size), Image.Resampling.LANCZOS)

    @classmethod
    def _draw_folder_icon(cls, kind, size):
        canvas = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)
        palette = {
            "desktop": "#D6A63B",
            "music": "#A77ACB",
            "pictures": "#55A579",
            "downloads": "#5791CB",
            "documents": "#7890AE",
            "videos": "#D36E61",
            "trash": "#82909C",
            "folder": "#E2B84E",
        }
        color = palette.get(kind, palette["folder"])
        if kind == "folder":
            draw.rounded_rectangle((5, 19, 59, 55), radius=6, fill=color)
            draw.rounded_rectangle((8, 12, 31, 25), radius=4, fill=color)
            draw.rounded_rectangle((7, 23, 57, 52), radius=5, fill="#F0C95E")
        elif kind == "desktop":
            draw.rounded_rectangle((8, 10, 56, 43), radius=5, outline=color, width=5)
            draw.rounded_rectangle((13, 15, 51, 38), radius=2, fill="#DCE8F1")
            draw.line((32, 43, 32, 51), fill=color, width=5)
            draw.line((21, 53, 43, 53), fill=color, width=5)
        elif kind == "music":
            draw.line((38, 12, 38, 43), fill=color, width=6)
            draw.line((38, 12, 54, 8), fill=color, width=6)
            draw.line((54, 8, 54, 38), fill=color, width=6)
            draw.ellipse((26, 39, 42, 54), fill=color)
            draw.ellipse((42, 34, 58, 49), fill=color)
        elif kind == "pictures":
            draw.rounded_rectangle((7, 9, 57, 55), radius=5, fill="#EEF5EF", outline=color, width=4)
            draw.ellipse((39, 16, 49, 26), fill="#E8B94A")
            draw.polygon(((11, 48), (25, 31), (34, 42), (43, 32), (54, 48)), fill=color)
        elif kind == "downloads":
            draw.line((32, 8, 32, 39), fill=color, width=7)
            draw.line((18, 27, 32, 41, 46, 27), fill=color, width=7)
            draw.line((13, 52, 51, 52), fill=color, width=6)
            draw.line((16, 45, 16, 52), fill=color, width=5)
            draw.line((48, 45, 48, 52), fill=color, width=5)
        elif kind == "documents":
            draw.rounded_rectangle((13, 6, 51, 58), radius=4, fill="#F3F5F8", outline=color, width=4)
            for y in (22, 32, 42):
                draw.line((21, y, 43, y), fill=color, width=3)
        elif kind == "videos":
            draw.rounded_rectangle((6, 13, 58, 51), radius=6, fill=color)
            draw.polygon(((27, 21), (27, 43), (45, 32)), fill="#FFFFFF")
        elif kind == "trash":
            draw.rectangle((16, 20, 48, 55), fill="#E9ECEF", outline=color, width=4)
            draw.rounded_rectangle((12, 13, 52, 20), radius=3, fill=color)
            draw.line((24, 27, 24, 48), fill=color, width=3)
            draw.line((32, 27, 32, 48), fill=color, width=3)
            draw.line((40, 27, 40, 48), fill=color, width=3)
        return canvas.resize((size, size), Image.Resampling.LANCZOS)

    @staticmethod
    def _image_thumbnail(path, size):
        try:
            with Image.open(path) as source:
                thumbnail = ImageOps.fit(
                    source.convert("RGB"),
                    (max(size * 2, 48), max(size * 2, 48))
                )
            thumbnail = thumbnail.convert("RGBA")
            mask = Image.new("L", thumbnail.size, 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, thumbnail.width - 1, thumbnail.height - 1),
                radius=max(3, size // 6),
                fill=255
            )
            thumbnail.putalpha(mask)
            return thumbnail.resize((size, size), Image.Resampling.LANCZOS)
        except (OSError, ValueError):
            return None
