import json
from functools import lru_cache
from os import getenv
import re
from threading import Lock
from time import monotonic, sleep

import requests

from app.metadata import FIELD_LIMITS, MAX_IMAGE_BYTES


BASE_URL = "https://openlibrary.org"
COVERS_URL = "https://covers.openlibrary.org"
SEARCH_FIELDS = (
    "key,title,author_name,cover_i,first_publish_year,editions,"
    "editions.key,editions.title,editions.cover_i,editions.isbn,"
    "editions.publisher,editions.publish_date,editions.language"
)
REQUEST_LOCK = Lock()
last_lookup = 0


class LookupUnavailable(Exception):
    pass


def source_path(value):
    if not isinstance(value, str):
        return ""
    if re.fullmatch(r"/(?:books/OL[0-9]{1,12}M|works/OL[0-9]{1,12}W)", value):
        return value
    if re.fullmatch(r"OL[0-9]{1,12}W", value):
        return "/works/" + value
    return ""


def cover_url(cover_id, size="M"):
    if isinstance(cover_id, int) and 0 < cover_id < 10**12:
        return f"{COVERS_URL}/b/id/{cover_id}-{size}.jpg?default=false"
    return ""


def download(url, *, params=None, limit):
    contact = getenv("OPEN_LIBRARY_CONTACT", "").strip()
    headers = {"User-Agent": f"Toshokan/1.0 ({contact or 'FACAMP academic project'})"}
    try:
        with requests.get(url, params=params, headers=headers, timeout=(3, 8),
                          stream=True, allow_redirects=False) as response:
            if response.status_code != 200:
                raise LookupUnavailable(f"Open Library returned HTTP {response.status_code}.")
            data = bytearray()
            for chunk in response.iter_content(32 * 1024):
                data.extend(chunk)
                if len(data) > limit:
                    raise LookupUnavailable("Open Library returned a file that was too large.")
            return bytes(data)
    except requests.RequestException as error:
        raise LookupUnavailable("Open Library could not be reached. Try again shortly.") from error


@lru_cache(maxsize=128)
def api_json(path, params, window):
    # Pace cache misses to Open Library's default one-request-per-second limit.
    global last_lookup
    with REQUEST_LOCK:
        sleep(max(0, last_lookup + 1 - monotonic()))
        last_lookup = monotonic()
    try:
        payload = json.loads(download(BASE_URL + path, params=dict(params), limit=2 * 1024 * 1024))
    except ValueError as error:
        raise LookupUnavailable("Open Library returned an unreadable response.") from error
    if not isinstance(payload, dict):
        raise LookupUnavailable("Open Library returned an unreadable response.")
    return payload


def clean_isbn(value):
    value = re.sub(r"[\s-]+", "", value.upper())
    return value if re.fullmatch(r"([0-9]{13}|[0-9]{9}[0-9X])", value) else ""


def text_values(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, str) and item]
    return []


def joined(value):
    return ", ".join(text_values(value))


def search_books(title, author, isbn):
    params = {"fields": SEARCH_FIELDS, "limit": 8}
    if isbn:
        params["q"] = "isbn:" + isbn
    else:
        if title:
            params["title"] = title
        if author:
            params["author"] = author

    payload = api_json("/search.json", tuple(params.items()), int(monotonic() // 600))
    results = []
    for work in payload.get("docs", []):
        work_path = source_path(work.get("key"))
        if not work_path.startswith("/works/"):
            continue
        editions = (work.get("editions") or {}).get("docs") or []
        edition = editions[0] if editions else {}
        edition_path = source_path(edition.get("key"))
        isbns = [clean_isbn(value) for value in text_values(edition.get("isbn"))]
        best_isbn = isbn if isbn in isbns else next(
            (value for value in isbns if len(value) == 13), next((value for value in isbns if value), "")
        )
        image_id = edition.get("cover_i") or work.get("cover_i")
        results.append({
            "source_path": edition_path or work_path,
            "work_path": work_path,
            "title": edition.get("title") or work.get("title") or "Untitled",
            "author": joined(work.get("author_name")),
            "isbn": best_isbn,
            "publisher": joined(edition.get("publisher")),
            "published": joined(edition.get("publish_date")),
            "language": joined(edition.get("language")),
            "cover_id": image_id if cover_url(image_id) else None,
        })
    return results


def work_details(work_path):
    work = api_json(work_path + ".json", (), int(monotonic() // 600))
    description = work.get("description", "")
    if isinstance(description, dict):
        description = description.get("value", "")
    return {
        "description": joined(description)[:FIELD_LIMITS["description"]],
        "subjects": ", ".join(text_values(work.get("subjects"))[:10])[:FIELD_LIMITS["subjects"]],
    }


def fetch_cover(cover_id):
    url = cover_url(cover_id, "L")
    if not url:
        raise ValueError("Choose a cover from an Open Library result.")
    return download(url, limit=MAX_IMAGE_BYTES)
