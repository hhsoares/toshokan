from flask import current_app

from app.catalog import list_books
from app.metadata import merge_metadata, metadata_for_books


def run_queries(account_email):
    db = current_app.mongo.db
    # Use allowlists so credentials and binary covers never appear in results.
    account_fields = {"_id": 0, "email": 1, "first_name": 1, "is_librarian": 1}
    account = db.users.find_one({"email": account_email}, account_fields)
    roles = list(db.users.aggregate([
        {"$group": {"_id": "$is_librarian", "total": {"$sum": 1}}},
        {"$project": {"_id": 0, "is_librarian": "$_id", "total": 1}},
        {"$sort": {"is_librarian": -1}},
    ]))
    pending = list(db.user_requests.find(
        {"status": "pending"}, {"_id": 0, "email": 1, "status": 1}
    ).sort("email"))

    books = list_books()
    records = metadata_for_books(books)
    editorial_fields = ("title", "author", "description")
    reviews = []
    missing = []
    for original in books:
        record = records.get(original.id, {})
        reviewed = bool(record.get("updated_at"))
        book = merge_metadata(original, record)
        if reviewed:
            reviews.append({"book_id": book.id, "title": book.title, "author": book.author})
        fields = [field for field in editorial_fields if not getattr(book, field).strip()]
        if fields:
            missing.append({"title": book.title, "fields": fields})

    return {
        "conta_por_email": account,
        "contas_por_perfil": roles,
        "pedidos_pendentes": pending,
        "revisoes_por_id_do_pdf": reviews,
        "indicadores_editoriais": {
            "pdfs": len(books),
            "revisados": len(reviews),
            "aguardando_revisao": len(books) - len(reviews),
            "metadados_completos": len(books) - len(missing),
            "campos_faltantes": missing,
        },
    }
