from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from os import fsencode, link
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from threading import Lock
from unicodedata import normalize

from flask import current_app
from pypdfium2 import PdfiumError
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from app.pdfs import pdf_metadata


BOOKS_DIR = Path(__file__).resolve().parent.parent / "books"
BOOK_ERRORS = (OSError, RuntimeError, ValueError, PdfiumError)
MAX_PDF_BYTES = 100 * 1024 * 1024
REMOVED_BOOKS_DIR = ".removed"
_catalog_write_lock = Lock()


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
    title, author = pdf_metadata(path)
    return Ebook(id=book_id(path), path=path, title=title, author=author)


def book_id(path):
    return sha256(fsencode(path.name)).hexdigest()[:24]


def books_directory():
    return Path(current_app.config.get("BOOKS_DIR", BOOKS_DIR))


def archived_pdf_path(path):
    return path.parent / REMOVED_BOOKS_DIR / path.name


def add_pdf(upload):
    if not upload or Path(upload.filename).suffix.lower() != ".pdf":
        raise ValueError("Choose a PDF file.")
    stem = secure_filename(upload.filename[:-4])[:240].rstrip(" .")
    if not stem:
        raise ValueError("Choose a PDF with a filename that contains letters or numbers.")

    directory = books_directory()
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / f"{stem}.pdf"
    with TemporaryDirectory(dir=directory, prefix=".upload-") as temp:
        staged = Path(temp) / destination.name
        size = 0
        with staged.open("wb") as output:
            while chunk := upload.stream.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_PDF_BYTES:
                    raise RequestEntityTooLarge()
                output.write(chunk)
        try:
            pdf_metadata(staged)
        except (RuntimeError, ValueError, PdfiumError) as error:
            raise ValueError("Choose a valid PDF with at least one page and no password.") from error

        with _catalog_write_lock:
            # A new copy needs its own ID so it does not inherit an archived book's metadata.
            if not destination.exists() and archived_pdf_path(destination).exists():
                destination = directory / f"{stem[:230]}-{token_hex(4)}.pdf"
            # Publish a complete file without replacing an existing book.
            link(staged, destination)
    return book_id(destination)


def archive_pdf(path):
    destination = archived_pdf_path(path)
    with _catalog_write_lock:
        if path.is_symlink() or not path.is_file():
            raise FileNotFoundError(path)
        destination.parent.mkdir(exist_ok=True)
        if destination.parent.is_symlink():
            raise OSError("The archive directory must not be a symbolic link.")
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        path.rename(destination)


def list_books():
    directory = books_directory()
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
