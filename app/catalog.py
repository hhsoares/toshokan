from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from os import fsencode
from pathlib import Path
from unicodedata import normalize

from flask import current_app
from pypdfium2 import PdfiumError

from app.pdfs import pdf_metadata


BOOKS_DIR = Path(__file__).resolve().parent.parent / "books"
BOOK_ERRORS = (OSError, RuntimeError, ValueError, PdfiumError)


@dataclass(frozen=True)
class Ebook:
    id: str
    path: Path
    title: str
    author: str
    isbn: str = ""
    publisher: str = ""
    published: str = ""
    language: str = ""
    subjects: str = ""
    description: str = ""
    source_path: str = ""
    has_saved_cover: bool = False

    def matches(self, query):
        details = " ".join((self.title, self.author, self.isbn, "pdf", self.subjects))
        return normalize("NFC", query).casefold() in normalize("NFC", details).casefold()


@lru_cache(maxsize=256)
def read_metadata(path, mtime_ns, size):
    # The file's modification time and size invalidate cached metadata on replacement.
    book_id = sha256(fsencode(path.name)).hexdigest()[:24]
    title, author = pdf_metadata(path)
    return Ebook(id=book_id, path=path, title=title, author=author)


def list_books():
    directory = Path(current_app.config.get("BOOKS_DIR", BOOKS_DIR))
    if not directory.is_dir():
        return []

    catalog = []
    for path in directory.iterdir():
        if path.suffix.lower() != ".pdf" or path.name.startswith("."):
            continue
        try:
            if path.is_symlink() or not path.is_file():
                continue
            stat = path.stat()
            catalog.append(read_metadata(path, stat.st_mtime_ns, stat.st_size))
        except BOOK_ERRORS as error:
            current_app.logger.warning("Skipping book %s (%s)", path.name, type(error).__name__)
    return sorted(catalog, key=lambda book: book.title.casefold())
