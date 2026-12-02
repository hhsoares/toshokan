from datetime import datetime, timezone
from secrets import compare_digest, token_urlsafe

from flask import Blueprint, abort, current_app, redirect, render_template, request, session, url_for
from pymongo import timeout
from pymongo.errors import PyMongoError
from werkzeug.exceptions import RequestEntityTooLarge

from app.auth import admin_required
from app.catalog import MAX_PDF_BYTES, add_pdf, archive_pdf
from app.metadata import (
    FIELD_LIMITS,
    MAX_IMAGE_BYTES,
    catalog_with_metadata,
    merge_metadata,
    metadata_collection,
    prepare_cover,
    saved_metadata,
)
from app.open_library import (
    LookupUnavailable,
    clean_isbn,
    cover_url,
    fetch_cover,
    search_books,
    source_path,
    work_details,
)
from app.routes.books import get_book


metadata_bp = Blueprint("metadata", __name__)
FIELD_LABELS = {
    "title": "Title",
    "author": "Author",
    "isbn": "ISBN",
    "publisher": "Publisher",
    "published": "Publication date",
    "language": "Language",
    "subjects": "Subjects",
    "description": "Description",
}


def protect_metadata_form():
    if "metadata_csrf" not in session:
        session["metadata_csrf"] = token_urlsafe(32)
    if request.method == "POST":
        token = request.form.get("csrf", "")
        if not compare_digest(token.encode(), session["metadata_csrf"].encode()):
            abort(403)


@metadata_bp.get("")
@admin_required
def index():
    query = request.args.get("q", "").strip()
    books = [book for book in catalog_with_metadata() if book.matches(query)]
    return render_template(
        "admin_metadata.html", books=books, catalog_query=query,
        show_removed=request.args.get("removed") == "1",
    )


@metadata_bp.route("/add", methods=["GET", "POST"])
@admin_required
def add():
    error, status = "", 200
    if request.method == "POST":
        request.max_content_length = MAX_PDF_BYTES + 65536
    try:
        protect_metadata_form()
        if request.method == "POST":
            book_id = add_pdf(request.files.get("pdf"))
            return redirect(url_for("metadata.edit", book_id=book_id, added="1"), code=303)
    except FileExistsError:
        error, status = "A book with this filename already exists. Rename the PDF and try again.", 409
    except RequestEntityTooLarge:
        error, status = "The PDF must be 100 MB or smaller.", 413
    except ValueError as exc:
        error, status = str(exc), 400
    except OSError as exc:
        current_app.logger.warning("Unable to save uploaded PDF: %s", type(exc).__name__)
        error, status = "The PDF could not be saved. Try again shortly.", 500
    return render_template("admin_add_book.html", error=error), status


@metadata_bp.route("/<book_id>/remove", methods=["GET", "POST"])
@admin_required
def remove(book_id):
    if request.method == "POST":
        request.max_content_length = 65536
    protect_metadata_form()
    original = get_book(book_id)
    book = merge_metadata(original, saved_metadata(book_id))
    error, status = "", 200
    if request.method == "POST":
        try:
            archive_pdf(book.path)
        except FileNotFoundError:
            abort(404)
        except FileExistsError:
            error, status = "An archived copy with this filename already exists.", 409
        except OSError as exc:
            current_app.logger.warning("Unable to remove PDF: %s", type(exc).__name__)
            error, status = "The book could not be removed. Try again shortly.", 500
        else:
            return redirect(url_for("metadata.index", removed="1"), code=303)
    return render_template("admin_remove_book.html", book=book, error=error), status


@metadata_bp.route("/<book_id>/metadata", methods=["GET", "POST"])
@admin_required
def edit(book_id):
    original = get_book(book_id)
    saved = saved_metadata(book_id)
    book = merge_metadata(original, saved)
    draft = {field: getattr(book, field) for field in FIELD_LIMITS}
    source = source_path(book.source_path)
    query = {field: draft[field] for field in ("title", "author", "isbn")}
    results = None
    reviewed = None
    image_id = None
    error = ""
    status = 200
    if request.method == "POST":
        request.max_content_length = MAX_IMAGE_BYTES + 65536
    protect_metadata_form()

    if request.method == "POST":
        draft = {field: request.form.get(field, "").strip() for field in FIELD_LIMITS}
        source = source_path(request.form.get("source_path"))
        image_id = request.form.get("cover_id", type=int)
        try:
            if not draft["title"]:
                raise ValueError("Enter a title.")
            for field, max_length in FIELD_LIMITS.items():
                if len(draft[field]) > max_length:
                    raise ValueError(f"{FIELD_LABELS[field]} is too long.")
            if draft["isbn"]:
                draft["isbn"] = clean_isbn(draft["isbn"])
                if not draft["isbn"]:
                    raise ValueError("Enter a 10-digit or 13-digit ISBN.")

            changes = {
                **draft,
                "source_path": source,
                "updated_at": datetime.now(timezone.utc),
                "updated_by": session["user"]["email"],
            }
            update = {"$set": changes}
            mode = request.form.get("cover_action", "keep")
            upload = request.files.get("cover_upload")
            if upload and upload.filename:
                changes["cover_data"] = prepare_cover(upload.read(MAX_IMAGE_BYTES + 1))
                changes["has_saved_cover"] = True
            elif mode == "online":
                changes["cover_data"] = prepare_cover(fetch_cover(image_id))
                changes["has_saved_cover"] = True
            elif mode == "original":
                changes["has_saved_cover"] = False
                update["$unset"] = {"cover_data": ""}
            with timeout(5):
                metadata_collection().update_one({"_id": book_id}, update, upsert=True)
        except ValueError as exc:
            error, status = str(exc), 400
        except LookupUnavailable as exc:
            error, status = str(exc) + " You can keep the current cover or upload an image.", 502
        except PyMongoError:
            error, status = "The changes could not be saved. Try again shortly.", 503
        else:
            return redirect(url_for("metadata.edit", book_id=book_id, saved="1"), code=303)

    elif request.args.get("search") == "1":
        query = {field: request.args.get(field, "").strip()[:FIELD_LIMITS[field]]
                 for field in query}
        isbn = clean_isbn(query["isbn"])
        if query["isbn"] and not isbn:
            error = "Enter a valid ISBN or clear the field to search by title and author."
        elif not (query["title"] or query["author"] or isbn):
            error = "Enter a title, author, or ISBN."
        else:
            try:
                results = search_books(query["title"], query["author"], isbn)
                reviewed = next(
                    (item for item in results if item["source_path"] == request.args.get("review")),
                    None,
                )
                if reviewed:
                    image_id = reviewed["cover_id"]
                    source = reviewed["source_path"]
                    draft.update({field: reviewed[field][:FIELD_LIMITS[field]]
                                  for field in FIELD_LIMITS if reviewed.get(field)})
                    try:
                        details = work_details(reviewed["work_path"])
                        draft.update({field: value for field, value in details.items() if value})
                    except LookupUnavailable:
                        error = "The description and subjects could not be loaded. You can still review this match."
            except LookupUnavailable as exc:
                error, status = str(exc), 502

    return render_template(
        "admin_metadata.html",
        book=book,
        draft=draft,
        source=source,
        search=query,
        results=results,
        reviewed=reviewed,
        online_cover=cover_url(image_id),
        cover_id=image_id,
        cover_url=cover_url,
        fields=FIELD_LABELS,
        limits=FIELD_LIMITS,
        error=error,
        show_added=request.method == "GET" and request.args.get("added") == "1",
        show_saved=request.method == "GET" and request.args.get("saved") == "1",
    ), status
