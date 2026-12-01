from app.metadata import FIELD_LIMITS


NONEMPTY_STRING = {"bsonType": "string", "minLength": 1}
ACCOUNT_FIELDS = {
    "_id": {"bsonType": "objectId"},
    "first_name": {"bsonType": ["string", "null"]},
    "last_name": {"bsonType": ["string", "null"]},
    "email": NONEMPTY_STRING,
    "password": {"bsonType": ["string", "null"]},
    "is_librarian": {"bsonType": "bool"},
}

SCHEMAS = {
    "users": {
        "bsonType": "object",
        "required": list(ACCOUNT_FIELDS),
        "properties": {
            **ACCOUNT_FIELDS,
            "suspended": {"bsonType": "bool"},
            "suspension_until": {"bsonType": ["string", "null"]},
        },
    },
    "user_requests": {
        "bsonType": "object",
        "required": [*ACCOUNT_FIELDS, "status"],
        "properties": {
            **ACCOUNT_FIELDS,
            "first_name": NONEMPTY_STRING,
            "last_name": NONEMPTY_STRING,
            "password": NONEMPTY_STRING,
            "is_librarian": {"enum": [False]},
            "status": {"enum": ["pending"]},
        },
    },
    "catalog_metadata": {
        "bsonType": "object",
        "required": ["_id", "title", "updated_at", "updated_by"],
        "properties": {
            **{field: {"bsonType": "string", "maxLength": limit}
               for field, limit in FIELD_LIMITS.items()},
            "_id": {"bsonType": "string", "pattern": "^[0-9a-f]{24}$"},
            "title": {**NONEMPTY_STRING, "maxLength": FIELD_LIMITS["title"]},
            "source_path": {"bsonType": "string"},
            "updated_at": {"bsonType": "date"},
            "updated_by": NONEMPTY_STRING,
            "cover_data": {"bsonType": "binData"},
            "has_saved_cover": {"bsonType": "bool"},
        },
    },
}


def create_schema(db):
    existing = set(db.list_collection_names())
    for name, schema in SCHEMAS.items():
        if name in existing and db[name].options().get("validator") != {"$jsonSchema": schema}:
            raise ValueError(f"A coleção {name} já existe com outra validação.")

    for name, schema in SCHEMAS.items():
        if name not in existing:
            db.create_collection(name, validator={"$jsonSchema": schema})

    db.users.create_index("email", unique=True, name="unique_email")
    db.user_requests.create_index("email", unique=True, name="unique_email")
    db.user_requests.create_index("status", name="request_status")
