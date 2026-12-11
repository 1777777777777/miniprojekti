from sqlalchemy import bindparam, text

from config import db
from util import MAX_FIELD_LENGTHS

REFERENCE_TYPES = ("book", "article", "inproceedings")


def get_references(folder_id=None):
    where = "WHERE folder_id = :folder_id" if folder_id is not None else ""
    sql = text(f"""
        SELECT
            r.*,
            f.name AS folder_name
        FROM reference_items AS r
        JOIN folders AS f ON f.id = r.folder_id
        {where}
        ORDER BY r.id
    """)

    rows = db.session.execute(sql, {"folder_id": folder_id}).mappings()
    return [dict(row) for row in rows]


def get_references_by_ids(ref_ids):
    unique_ids = list(dict.fromkeys(ref_ids))
    if not unique_ids:
        return []

    sql = text("""
        SELECT
            r.*,
            f.name AS folder_name
        FROM reference_items AS r
        JOIN folders AS f ON f.id = r.folder_id
        WHERE r.id IN :ids
        ORDER BY r.id
    """).bindparams(bindparam("ids", expanding=True))

    rows = db.session.execute(sql, {"ids": unique_ids}).mappings()
    return [dict(row) for row in rows]


def _folder_keys(folder_id):
    # Finds all references that use the same key
    sql = text("SELECT key FROM reference_items WHERE folder_id = :folder_id")
    return set(db.session.execute(sql, {"folder_id": folder_id}).scalars())


def _disambiguate_key(base_key, existing_keys):
    max_length = MAX_FIELD_LENGTHS["key"]
    base = base_key[:max_length] or "Reference"
    if base not in existing_keys:
        return base # Returns base key if there are no duplicates

    suffix_number = 2
    while True:
        suffix = f"_{suffix_number}"
        candidate = f"{base[:max_length - len(suffix)]}{suffix}"
        if candidate not in existing_keys: # Increments suffix until no duplicates are found
            return candidate
        suffix_number += 1


def next_reference_key(base_key, folder_id):
    if folder_id is None:
        return base_key[:MAX_FIELD_LENGTHS["key"]] or "Reference"

    return _disambiguate_key(base_key, _folder_keys(folder_id)) # Adds suffix if there are multiple with the same key


def move_references(ref_ids, target_folder_id):
    references = get_references_by_ids(ref_ids)
    to_move = [ref for ref in references if ref["folder_id"] != target_folder_id]
    if not to_move:
        return 0

    existing_keys = _folder_keys(target_folder_id)
    update_sql = text("""
        UPDATE reference_items
        SET folder_id = :folder_id, key = :key
        WHERE id = :id
    """)
    # update existing_keys as we go, so that two refs in same selection don't get the same key
    for ref in to_move:
        new_key = _disambiguate_key(ref["key"], existing_keys)
        existing_keys.add(new_key)
        db.session.execute(
            update_sql,
            {"folder_id": target_folder_id, "key": new_key, "id": ref["id"]},
        )

    db.session.commit()
    return len(to_move)


def create_reference(ref_type, data, folder_id):
    if ref_type not in REFERENCE_TYPES:
        raise ValueError(f"Unknown reference type: {ref_type}")

    params = {
        "folder_id": folder_id,
        "ref_type": ref_type,

        # shared fields
        "key": data["key"],
        "title": data["title"],
        "author": data["author"],
        "year": data["year"],

        # type based
        "publisher": data.get("publisher"),
        "journal": data.get("journal"),
        "booktitle": data.get("booktitle"),
        "pages": data.get("pages", ""),
    }

    sql = text("""
        INSERT INTO reference_items (
            folder_id, ref_type, key, title, author,
            year, publisher, journal, booktitle, pages
        ) VALUES (
            :folder_id, :ref_type, :key, :title, :author,
            :year, :publisher, :journal, :booktitle, :pages
        )
    """)

    result = db.session.execute(sql, params)
    db.session.commit()

    return result.lastrowid


def get_reference(ref_type, ref_id):
    if ref_type not in REFERENCE_TYPES:
        return None

    sql = text("""
        SELECT *
        FROM reference_items
        WHERE id = :id
          AND ref_type = :ref_type
    """)

    row = db.session.execute(
        sql,
        {"id": ref_id, "ref_type": ref_type},
    ).mappings().first()

    return dict(row) if row is not None else None


def update_reference(ref_type, ref_id, data):
    if ref_type not in REFERENCE_TYPES:
        return False

    columns = ", ".join(f"{key} = :{key}" for key in data)
    sql = text(f"""
        UPDATE reference_items
        SET {columns}
        WHERE id = :id
          AND ref_type = :ref_type
    """)

    result = db.session.execute(
        sql,
        {**data, "id": ref_id, "ref_type": ref_type},
    )
    db.session.commit()

    return result.rowcount > 0


def remove_reference(ref_type, ref_id):
    if ref_type not in REFERENCE_TYPES:
        return False

    sql = text("""
        DELETE FROM reference_items
        WHERE id = :id
          AND ref_type = :ref_type
    """)

    result = db.session.execute(
        sql,
        {"id": ref_id, "ref_type": ref_type},
    )
    db.session.commit()

    return result.rowcount > 0


def remove_references(ref_ids):
    unique_ids = list(dict.fromkeys(ref_ids))
    if not unique_ids:
        return 0

    sql = text("""
        DELETE FROM reference_items
        WHERE id IN :ids
    """).bindparams(bindparam("ids", expanding=True))

    result = db.session.execute(sql, {"ids": unique_ids})
    db.session.commit()
    return result.rowcount
