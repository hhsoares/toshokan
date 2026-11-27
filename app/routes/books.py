from io import BytesIO
from zipfile import ZipFile

from flask import Blueprint, abort, jsonify, make_response, redirect, render_template
from flask import request, send_file, session, url_for

from app.catalog import BOOK_ERRORS, MAX_COVER_SIZE, list_books, read_entry
from app.metadata import catalog_with_metadata, merge_metadata, saved_metadata
from app.pdfs import pdf_cover


books_bp = Blueprint("books", __name__)

READER_POLICY = (
    "default-src 'self'; "
    "frame-src 'self' blob:; "
    "img-src 'self' blob: data:; "
    "font-src 'self' blob: data:; "
    "style-src 'self' 'unsafe-inline' blob:; "
    "object-src 'none'; base-uri 'self'; form-action 'none'"
)


def get_book(book_id):
    for book in list_books():
        if book.id == book_id:
            return book
    abort(404)


def private_file(source, mime, **options):
    response = send_file(source, mimetype=mime, conditional=True, **options)
    response.cache_control.private = True
    response.cache_control.no_cache = True
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@books_bp.get("/")
def get_books():
    if not session.get("user"):
        abort(401)

    query = request.args.get("q", "").strip()
    return jsonify([
        {
            "_id": book.id,
            "name": book.title,
            "author": book.author,
            "isbn13": book.isbn if len(book.isbn) == 13 else "",
            "image": url_for("books.cover", book_id=book.id) if book.has_cover else "",
            "read_url": url_for("books.reader", book_id=book.id),
            "format": book.format,
            "isbn": book.isbn,
            "publisher": book.publisher,
            "published": book.published,
            "language": book.language,
            "subjects": book.subjects,
            "description": book.description,
        }
        for book in catalog_with_metadata()
        if book.matches(query)
    ])


@books_bp.get("/<book_id>/read")
def reader(book_id):
    if not session.get("user"):
        return redirect(url_for("login"))

    book = get_book(book_id)
    book = merge_metadata(book, saved_metadata(book_id))
    response = make_response(render_template("reader.html", book=book))
    policy = READER_POLICY
    if book.format == "pdf":
        policy += "; worker-src 'self'; script-src 'self' 'wasm-unsafe-eval'"
    response.headers["Content-Security-Policy"] = policy
    return response


@books_bp.get("/<book_id>/file")
def ebook_file(book_id):
    if not session.get("user"):
        abort(401)

    book = get_book(book_id)
    mime = "application/pdf" if book.format == "pdf" else "application/epub+zip"
    try:
        return private_file(book.path, mime, as_attachment=True)
    except FileNotFoundError:
        abort(404)


@books_bp.get("/<book_id>/cover")
def cover(book_id):
    if not session.get("user"):
        abort(401)

    book = get_book(book_id)
    imported_cover = saved_metadata(book_id, cover_only=True).get("cover_data")
    if imported_cover:
        return private_file(BytesIO(imported_cover), "image/jpeg")
    if not book.has_cover:
        abort(404)
    try:
        if book.format == "pdf":
            stat = book.path.stat()
            image = pdf_cover(book.path, stat.st_mtime_ns, stat.st_size)
            return private_file(BytesIO(image), "image/jpeg")
        with ZipFile(book.path) as archive:
            image = read_entry(archive, book.cover_path, MAX_COVER_SIZE)
    except BOOK_ERRORS:
        abort(404)
    return private_file(BytesIO(image), book.cover_type)
