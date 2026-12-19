from pathlib import Path


FILE_KIND_EXTENSIONS = {
    "pdf": {".pdf"},
    "word": {".doc", ".docm", ".docx", ".odt", ".rtf"},
    "excel": {".csv", ".ods", ".xls", ".xlsm", ".xlsx"},
    "powerpoint": {".ppt", ".pptm", ".pptx"},
    "image": {".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"},
    "text": {
        ".cfg", ".css", ".html", ".ini", ".js", ".json", ".log", ".md",
        ".py", ".txt", ".xml", ".yaml", ".yml"
    },
    "audio": {".aac", ".flac", ".m4a", ".mp3", ".ogg", ".wav", ".wma"},
    "video": {".avi", ".mkv", ".mov", ".mp4", ".mpeg", ".mpg", ".wmv"},
    "archive": {".7z", ".gz", ".rar", ".tar", ".zip"},
}

FILE_KIND_LABELS = {
    "pdf": "PDF Document",
    "word": "Word Document",
    "excel": "Excel Workbook",
    "powerpoint": "PowerPoint",
    "image": "Image File",
    "text": "Text Document",
    "audio": "Audio File",
    "video": "Video File",
    "archive": "Archive",
}

IMAGE_LABELS = {
    ".bmp": "BMP Image",
    ".gif": "GIF Image",
    ".jpeg": "JPEG Image",
    ".jpg": "JPEG Image",
    ".png": "PNG Image",
    ".tif": "TIFF Image",
    ".tiff": "TIFF Image",
    ".webp": "WebP Image",
}


def get_file_kind(path):
    extension = Path(path).suffix.casefold()
    for kind, extensions in FILE_KIND_EXTENSIONS.items():
        if extension in extensions:
            return kind
    return "file"


def get_file_type_label(path):
    extension = Path(path).suffix.casefold()
    kind = get_file_kind(path)
    if kind == "image":
        return IMAGE_LABELS[extension]
    if extension == ".csv":
        return "CSV Spreadsheet"
    if extension == ".md":
        return "Markdown Document"
    if extension == ".py":
        return "Python File"
    if kind in FILE_KIND_LABELS:
        return FILE_KIND_LABELS[kind]
    return f"{extension[1:].upper()} File" if extension else "File"
