import argparse
import getpass
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from secrets import token_hex
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from bson import ObjectId, json_util
from dotenv import load_dotenv
from pymongo import timeout
from pymongo.errors import OperationFailure, PyMongoError


DEMO_DB = "toshokan_demo"
DEMO_PORT = 5001
SCRIPT_DIR = Path(__file__).resolve().parent
SAMPLE_BOOKS = SCRIPT_DIR / "sample_books"
DEMO_BOOKS = SCRIPT_DIR / "demo_books"
ADMIN = "admin@toshokan.example"
READER = "leitor@toshokan.example"
APPLICANT = "pendente@toshokan.example"
BOOK_REVIEWS = {
    "arte-em-papel.pdf": "Um guia fictício para criar composições com recortes de papel.",
    "ceu-de-inverno.pdf": "",
}


def prepare_demo_books():
    from app.catalog import archived_pdf_path

    DEMO_BOOKS.mkdir(parents=True, exist_ok=True)
    for sample in SAMPLE_BOOKS.glob("*.pdf"):
        destination = DEMO_BOOKS / sample.name
        if destination.exists() or archived_pdf_path(destination).exists():
            continue
        with TemporaryDirectory(dir=DEMO_BOOKS, prefix=".sample-") as temp:
            staged = Path(temp) / sample.name
            copyfile(sample, staged)
            try:
                os.link(staged, destination)
            except FileExistsError:
                # Another demo command can prepare the same sample at startup.
                pass


def account(email, name, password, *, librarian=False):
    return {
        "first_name": name,
        "last_name": "Demonstração",
        "email": email,
        "password": password,
        "is_librarian": librarian,
    }


def seed(db, books, password):
    by_name = {book.path.name: book for book in books}

    for user in (account(ADMIN, "Admin", password, librarian=True), account(READER, "Leitor", password)):
        db.users.update_one({"email": user["email"]}, {"$setOnInsert": user}, upsert=True)

    if not db.users.find_one({"email": APPLICANT}, {"_id": 1}):
        request = {**account(APPLICANT, "Cadastro", password), "status": "pending"}
        db.user_requests.update_one({"email": APPLICANT}, {"$setOnInsert": request}, upsert=True)

    now = datetime.now(timezone.utc)
    for filename, description in BOOK_REVIEWS.items():
        book = by_name.get(filename)
        if book is None:
            continue
        review = {
            "title": book.title,
            "author": book.author,
            "description": description,
            "language": "Português",
            "updated_at": now,
            "updated_by": ADMIN,
        }
        db.catalog_metadata.update_one({"_id": book.id}, {"$setOnInsert": review}, upsert=True)


def check_integrity(db):
    if not db.users.find_one({"email": ADMIN}, {"_id": 1}):
        raise ValueError("Execute setup com a carga de demonstração antes de check.")

    invalid_id = ObjectId()
    scenarios = (
        (db.users, {**account(ADMIN, "Teste", "ficticia"), "_id": ObjectId()}, 11000),
        (db.user_requests, {
            **account(f"teste-{invalid_id}@toshokan.example", "Teste", "ficticia"),
            "_id": invalid_id,
            "status": "invalid",
        }, 121),
    )
    for collection, document, expected_code in scenarios:
        try:
            collection.insert_one(document)
        except OperationFailure as error:
            if error.code != expected_code:
                raise
        else:
            collection.delete_one({"_id": document["_id"]})
            raise ValueError(f"{collection.name} aceitou um documento que deveria rejeitar.")
    print("Índice rejeitou e-mail duplicado (11000). Validador rejeitou status inválido (121).")


def export_demo(db, collection_names, books, output):
    from app.catalog import REMOVED_BOOKS_DIR, books_directory

    records = {
        name: json_util.dumps(list(db[name].find()), json_options=json_util.CANONICAL_JSON_OPTIONS)
        for name in collection_names
    }
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        for name, data in records.items():
            archive.writestr(f"collections/{name}.json", data)
        for book in books:
            archive.write(book.path, f"books/{book.path.name}")
        removed_directory = books_directory() / REMOVED_BOOKS_DIR
        if removed_directory.is_dir():
            for pdf in removed_directory.iterdir():
                if pdf.suffix.lower() == ".pdf" and not pdf.is_symlink() and pdf.is_file():
                    archive.write(pdf, f"books/{REMOVED_BOOKS_DIR}/{pdf.name}")
    print(f"Exportação criada em {output}")


def main():
    parser = argparse.ArgumentParser(description=f"Base de demonstração do Toshokan ({DEMO_DB}).")
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("setup", help="Criar coleções, índices e carga fictícia.")
    setup.add_argument("--schema-only", action="store_true", help="Criar as estruturas sem carregar dados.")
    commands.add_parser("queries", help="Executar as cinco consultas principais.")
    commands.add_parser("check", help="Verificar rejeição de duplicata e documento inválido.")
    export = commands.add_parser("export", help="Exportar coleções e PDFs da demonstração em ZIP.")
    export.add_argument("output", type=Path, help="Caminho de um novo arquivo ZIP.")
    commands.add_parser("serve", help=f"Executar a demonstração local na porta {DEMO_PORT}.")
    args = parser.parse_args()

    load_dotenv(SCRIPT_DIR.parent / ".env")
    if not os.getenv("MONGO_URI"):
        parser.error("Configure MONGO_URI no .env conforme o README.")

    from app import app
    from app.catalog import list_books
    from database.queries import run_queries
    from database.schema import SCHEMAS, create_schema

    db = app.mongo.cx[DEMO_DB]
    app.mongo.db = db
    app.config["BOOKS_DIR"] = DEMO_BOOKS

    try:
        prepare_demo_books()
        if args.command == "setup" and not args.schema_only:
            password = os.getenv("TOSHOKAN_DEMO_PASSWORD") or getpass.getpass("Escolha uma senha fictícia: ")
            if not password.strip():
                parser.error("Informe uma senha fictícia para a demonstração.")

        with app.app_context(), timeout(20):
            if args.command == "setup":
                create_schema(db)
                if not args.schema_only:
                    seed(db, list_books(), password)
                print(f"Estrutura pronta em {DEMO_DB}.")
            else:
                if not set(SCHEMAS).issubset(db.list_collection_names()):
                    raise ValueError("Execute setup primeiro.")
                if args.command == "queries":
                    print(json.dumps(run_queries(ADMIN), ensure_ascii=False, indent=2))
                elif args.command == "check":
                    check_integrity(db)
                elif args.command == "export":
                    export_demo(db, SCHEMAS, list_books(), args.output)

        if args.command == "serve":
            # Browsers share cookies across ports on the same host.
            app.config.update(SESSION_COOKIE_NAME="toshokan_demo_session", SECRET_KEY=token_hex(32))
            app.run(host="127.0.0.1", port=DEMO_PORT, debug=False)
    except PyMongoError as error:
        parser.exit(1, f"Falha no MongoDB ({type(error).__name__}, código {getattr(error, 'code', None)}).\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
