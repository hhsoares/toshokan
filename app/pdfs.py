from functools import lru_cache
from io import BytesIO
from threading import Lock
from unicodedata import normalize

from pypdfium2 import PdfDocument


# PDFium cannot process multiple documents at once in a single process.
_pdfium_lock = Lock()


def pdf_metadata(path):
    with _pdfium_lock, PdfDocument(path) as document:
        if not len(document):
            raise ValueError("PDF has no pages")
        title = document.get_metadata_value("Title").strip()
        author = document.get_metadata_value("Author").strip()

    stem = normalize("NFC", path.stem)
    filename_title, _, filename_author = stem.partition(" - ")
    return title or filename_title, author or filename_author


@lru_cache(maxsize=128)
def pdf_cover(path, mtime_ns, size):
    with _pdfium_lock, PdfDocument(path) as document:
        page = document[0]
        scale = min(2, 480 / max(page.get_size()))
        bitmap = page.render(scale=scale)
        try:
            image = bitmap.to_pil().convert("RGB")
        finally:
            bitmap.close()
    with BytesIO() as output:
        image.save(output, format="JPEG", quality=85)
        return output.getvalue()
