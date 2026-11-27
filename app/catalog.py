from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from os import fsencode
from pathlib import Path
from posixpath import dirname, join, normpath
from unicodedata import normalize
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from flask import current_app
from pypdfium2 import PdfiumError

from app.pdfs import pdf_metadata


BOOKS_DIR = Path(__file__).resolve().parent.parent / "books"
MAX_XML_SIZE = 2 * 1024 * 1024
MAX_COVER_SIZE = 10 * 1024 * 1024
COVER_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
EPUB_ERRORS = (BadZipFile, ElementTree.ParseError, KeyError, OSError, RuntimeError, ValueError)
BOOK_ERRORS = (*EPUB_ERRORS, PdfiumError)


@dataclass(frozen=True)
class Ebook:
    id: str
    path: Path
    title: str
    author: str
    isbn: str = ""
    cover_path: str = ""
    cover_type: str = ""
    publisher: str = ""
    published: str = ""
    language: str = ""
    subjects: str = ""
    description: str = ""
    source_path: str = ""
    has_saved_cover: bool = False

    @property
    def format(self):
        return self.path.suffix[1:].lower()

    @property
    def has_cover(self):
        return self.has_saved_cover or self.format == "pdf" or bool(self.cover_path)

    def matches(self, query):
        details = " ".join((self.title, self.author, self.isbn, self.format, self.subjects))
        return normalize("NFC", query).casefold() in normalize("NFC", details).casefold()


def read_entry(archive, name, max_size):
    entry = archive.getinfo(name)
    if entry.file_size > max_size:
        raise ValueError("EPUB entry is too large")
    return archive.read(entry)


def read_xml(archive, name):
    data = read_entry(archive, name, MAX_XML_SIZE)
    if b"<!DOCTYPE" in data.replace(b"\0", b"").upper():
        raise ValueError("EPUB package metadata cannot use a document type declaration")
    return ElementTree.fromstring(data)


def archive_path(package_path, href):
    target = urlsplit(href)
    if target.scheme or target.netloc or not target.path:
        return ""
    path = normpath(join(dirname(package_path), unquote(target.path)))
    if path.startswith(("/", "../")) or path == "..":
        return ""
    return path


def get_isbn(metadata):
    for identifier in metadata.findall("{*}identifier"):
        value = (identifier.text or "").strip()
        if value.lower().startswith("urn:isbn:"):
            value = value[9:]
        elif value.lower().startswith("isbn:"):
            value = value[5:]
        value = value.replace("-", "").replace(" ", "").upper()
        if len(value) == 13 and value.isascii() and value.isdigit():
            return value
        if len(value) == 10 and value.isascii() and value[:9].isdigit() and value[-1] in "0123456789X":
            return value
    return ""


def find_cover(archive, package, package_path, metadata):
    legacy_cover = metadata.find("{*}meta[@name='cover']")
    cover_id = legacy_cover.get("content") if legacy_cover is not None else None
    for item in package.findall("{*}manifest/{*}item"):
        if "cover-image" not in item.get("properties", "").split() and (
            not cover_id or item.get("id") != cover_id
        ):
            continue
        mime = item.get("media-type")
        path = archive_path(package_path, item.get("href", ""))
        if mime in COVER_TYPES and path in archive.namelist():
            if archive.getinfo(path).file_size <= MAX_COVER_SIZE:
                return path, mime
    return "", ""


@lru_cache(maxsize=256)
def read_metadata(path, mtime_ns, size):
    # The file's modification time and size invalidate cached metadata on replacement.
    book_id = sha256(fsencode(path.name)).hexdigest()[:24]
    if path.suffix.lower() == ".pdf":
        title, author = pdf_metadata(path)
        return Ebook(id=book_id, path=path, title=title, author=author)

    with ZipFile(path) as archive:
        if read_entry(archive, "mimetype", 64).strip() != b"application/epub+zip":
            raise ValueError("File is not an EPUB")
        container = read_xml(archive, "META-INF/container.xml")
        rootfile = container.find("{*}rootfiles/{*}rootfile")
        if rootfile is None or not rootfile.get("full-path"):
            raise ValueError("EPUB is missing its package path")
        package_path = rootfile.get("full-path")
        package = read_xml(archive, package_path)
        metadata = package.find("{*}metadata")
        if metadata is None or not package.findall("{*}spine/{*}itemref"):
            raise ValueError("EPUB is missing metadata or its reading order")

        authors = [item.text.strip() for item in metadata.findall("{*}creator")
                   if item.text and item.text.strip()]
        cover_path, cover_type = find_cover(archive, package, package_path, metadata)
        return Ebook(
            id=book_id,
            path=path,
            title=metadata.findtext("{*}title", "").strip() or path.stem,
            author=", ".join(dict.fromkeys(authors)),
            isbn=get_isbn(metadata),
            cover_path=cover_path,
            cover_type=cover_type,
        )


def list_books():
    directory = Path(current_app.config.get("BOOKS_DIR", BOOKS_DIR))
    if not directory.is_dir():
        return []

    catalog = []
    for path in directory.iterdir():
        if path.suffix.lower() not in {".epub", ".pdf"} or path.name.startswith("."):
            continue
        try:
            if path.is_symlink() or not path.is_file():
                continue
            stat = path.stat()
            catalog.append(read_metadata(path, stat.st_mtime_ns, stat.st_size))
        except BOOK_ERRORS as error:
            current_app.logger.warning("Skipping book %s (%s)", path.name, type(error).__name__)
    return sorted(catalog, key=lambda book: book.title.casefold())
