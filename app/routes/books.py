from io import BytesIO
from zipfile import ZipFile

from flask import Blueprint, abort, jsonify, make_response, redirect, render_template
from flask import request, send_file, session, url_for

from app.epubs import EPUB_ERRORS, MAX_COVER_SIZE, list_ebooks, read_entry


books_bp = Blueprint("books", __name__)

READER_POLICY = (
    "default-src 'self'; "
    "frame-src 'self' blob:; "
    "img-src 'self' blob: data:; "
    "font-src 'self' blob: data:; "
    "style-src 'self' 'unsafe-inline' blob:; "
    "object-src 'none'; base-uri 'self'; form-action 'none'"
)


def get_ebook(book_id):
    for book in list_ebooks():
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
            "image": url_for("books.cover", book_id=book.id) if book.cover_path else "",
            "read_url": url_for("books.reader", book_id=book.id),
        }
        for book in list_ebooks()
        if book.matches(query)
    ])


@books_bp.get("/<book_id>/read")
def reader(book_id):
    if not session.get("user"):
        return redirect(url_for("login"))

    response = make_response(render_template("reader.html", book=get_ebook(book_id)))
    response.headers["Content-Security-Policy"] = READER_POLICY
    return response


@books_bp.get("/<book_id>/file")
def ebook_file(book_id):
    if not session.get("user"):
        abort(401)

    book = get_ebook(book_id)
    try:
        return private_file(book.path, "application/epub+zip", as_attachment=True)
    except FileNotFoundError:
        abort(404)


@books_bp.get("/<book_id>/cover")
def cover(book_id):
    if not session.get("user"):
        abort(401)

    book = get_ebook(book_id)
    if not book.cover_path:
        abort(404)
    try:
        with ZipFile(book.path) as archive:
            image = read_entry(archive, book.cover_path, MAX_COVER_SIZE)
    except EPUB_ERRORS:
        abort(404)
    return private_file(BytesIO(image), book.cover_type)
