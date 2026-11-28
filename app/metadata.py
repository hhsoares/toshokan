from dataclasses import replace
from io import BytesIO

from flask import current_app
from PIL import Image, ImageOps
from pymongo import timeout
from pymongo.errors import PyMongoError

from app.catalog import list_books


FIELD_LIMITS = {
    "title": 320,
    "author": 240,
    "isbn": 20,
    "publisher": 200,
    "published": 80,
    "language": 100,
    "subjects": 800,
    "description": 5000,
}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def metadata_collection():
    return current_app.mongo.db.catalog_metadata


def merge_metadata(book, record):
    return replace(
        book,
        **{field: record[field] for field in FIELD_LIMITS if field in record},
        source_path=record.get("source_path", ""),
        has_saved_cover=record.get("has_saved_cover", False),
    )


def saved_metadata(book_id, *, cover_only=False):
    projection = {"cover_data": 1} if cover_only else {"cover_data": 0}
    try:
        with timeout(3):
            return metadata_collection().find_one({"_id": book_id}, projection) or {}
    except PyMongoError:
        current_app.logger.warning("Catalog metadata lookup failed; using file metadata")
        return {}


def metadata_for_books(books):
    if not books:
        return {}
    with timeout(3):
        return {
            doc["_id"]: doc
            for doc in metadata_collection().find(
                {"_id": {"$in": [book.id for book in books]}}, {"cover_data": 0}
            )
        }


def catalog_with_metadata():
    books = list_books()
    try:
        records = metadata_for_books(books)
    except PyMongoError:
        current_app.logger.warning("Catalog metadata is unavailable; using file metadata")
        return books
    updated = (merge_metadata(book, records.get(book.id, {})) for book in books)
    return sorted(updated, key=lambda book: book.title.casefold())


def editorial_indicators():
    books = list_books()
    records = metadata_for_books(books)
    reviewed = sum(bool(record.get("updated_at")) for record in records.values())
    complete = 0
    for original in books:
        book = merge_metadata(original, records.get(original.id, {}))
        if all(value and value.strip() for value in (book.title, book.author, book.description)):
            complete += 1
    total = len(books)
    return {
        "available": total,
        "reviewed": reviewed,
        "pending": total - reviewed,
        "complete": complete,
        "complete_percent": round(100 * complete / total, 1) if total else None,
    }


def prepare_cover(data):
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise ValueError("Choose an image under 5 MB.")
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP", "GIF")) as source:
            if source.width * source.height > 24_000_000:
                raise ValueError("Choose an image under 24 megapixels.")
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((640, 960), Image.Resampling.LANCZOS)
        with BytesIO() as output:
            image.save(output, format="JPEG", quality=86, optimize=True)
            return output.getvalue()
    except (OSError, Image.DecompressionBombError) as error:
        raise ValueError("Choose a valid JPEG, PNG, WebP, or GIF image.") from error
