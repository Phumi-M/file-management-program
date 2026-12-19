import tempfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from ui.icon_provider import IconProvider


def run_tests():
    with tempfile.TemporaryDirectory() as temporary_directory:
        root = Path(temporary_directory)
        word_path = root / "report.docx"
        word_path.write_text("document", encoding="utf-8")
        excel_path = root / "budget.xlsx"
        excel_path.write_text("spreadsheet", encoding="utf-8")
        image_path = root / "photo.png"
        Image.new("RGB", (80, 40), "#d6a63b").save(image_path)
        broken_image_path = root / "broken.png"
        broken_image_path.write_text("not an image", encoding="utf-8")
        documents_path = root / "Documents"
        documents_path.mkdir()

        with patch(
            "ui.icon_provider.ImageTk.PhotoImage",
            side_effect=lambda image, master: image
        ):
            provider = IconProvider(master=None)
            word_icon = provider.path_icon(word_path)
            excel_icon = provider.path_icon(excel_path)
            image_icon = provider.path_icon(image_path, size=32)
            broken_image_icon = provider.path_icon(broken_image_path)
            folder_icon = provider.path_icon(documents_path)

        assert word_icon.size == (24, 24)
        assert excel_icon.size == (24, 24)
        assert word_icon.getpixel((12, 21)) != excel_icon.getpixel((12, 21))
        assert image_icon.size == (32, 32)
        assert broken_image_icon.size == (24, 24)
        assert folder_icon.size == (24, 24)
        assert provider._folder_kind(Path("Desktop")) == "desktop"
        assert provider._folder_kind(Path("Music")) == "music"
        assert provider._folder_kind(Path("Pictures")) == "pictures"
        print("PASS: File types and special folders receive distinct icons")
        print("PASS: Image thumbnails and unreadable image fallbacks render correctly")
        provider.clear_thumbnail_cache()
        assert not any(key[0] == "image" for key in provider._cache)
        assert ("file", "word", 24) in provider._cache
        print("PASS: Thumbnail cache clears without removing reusable file icons")


if __name__ == "__main__":
    run_tests()
