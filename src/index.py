from os import getenv

from flask import abort, jsonify, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from config import app, db
from db_helper import reset_db, seed_db, setup_db
from repositories.folder_repository import (
    DEFAULT_FOLDER_NAME,
    create_folder,
    delete_folder,
    get_folder,
    get_folders,
    get_or_create_default_folder,
    next_folder_name,
    rename_folder,
)
from repositories.reference_repository import (
    create_reference,
    get_reference,
    get_references,
    remove_reference,
    update_reference,
)

REFERENCE_FIELDS = {
    "book": ("key", "author", "title", "year", "publisher", "pages"),
    "article": ("key", "author", "title", "year", "journal", "pages"),
    "inproceedings": ("key", "author", "title", "year", "booktitle", "pages"),
}

REQUIRED_FIELDS = {
    "book": ("key", "author", "title", "year", "publisher"),
    "article": ("key", "author", "title", "year", "journal"),
    "inproceedings": ("key", "author", "title", "year", "booktitle"),
}

SQLITE_MAX_INTEGER = "9223372036854775807"
MAX_FOLDER_NAME_LENGTH = 100
MAX_FIELD_LENGTHS = {
    "key": 100,
    "author": 500,
    "title": 500,
    "publisher": 300,
    "journal": 300,
    "booktitle": 300,
    "pages": 50,
}

SEARCHABLE_FIELDS = (
    "key",
    "author",
    "title",
    "year",
    "publisher",
    "journal",
    "booktitle",
)

def reference_matches(reference, query):
    # Toimii sekä sanakirjoille että SQLAlchemy Row -tuloksille.
    data = reference if isinstance(reference, dict) else reference._mapping

    query = query.casefold()
    return any(
        query in str(data.get(field, "") or "").casefold()
        for field in SEARCHABLE_FIELDS
    )


def read_reference_form(ref_type):
    fields = REFERENCE_FIELDS[ref_type]
    return {f: request.form.get(f, "").strip() for f in fields}


def validate_reference_form(ref_type, filled):
    required = REQUIRED_FIELDS[ref_type]
    if any(not filled[f] for f in required):
        return "All required fields must be filled."

    for field in REFERENCE_FIELDS[ref_type]:
        max_len = MAX_FIELD_LENGTHS.get(field)
        if max_len and len(filled[field]) > max_len:
            return f"Maximum length for {field} is {max_len} characters."

    year = filled["year"]
    normalized_year = year.lstrip("0") if year.isascii() and year.isdecimal() else ""
    if not normalized_year:
        return "Publication year must be a positive number."

    if len(normalized_year) > len(SQLITE_MAX_INTEGER) or (
        len(normalized_year) == len(SQLITE_MAX_INTEGER)
        and normalized_year > SQLITE_MAX_INTEGER
    ):
        return "Publication year is too large."

    filled["year"] = normalized_year
    return None


def _load_folder_view(selected_folder_id=None):
    folders = get_folders()
    active_folder = None
    if selected_folder_id is not None:
        active_folder = next(
            (folder for folder in folders if folder["id"] == selected_folder_id),
            None,
        )
    if active_folder is None and folders:
        active_folder = folders[0]

    references = (
        get_references(folder_id=active_folder["id"])
        if active_folder is not None
        else []
    )
    return folders, active_folder, references


@app.get("/")
def index():
    folder_id = request.args.get("folder", type=int)
    query = request.args.get("query", "").strip()
    folders, active_folder, references = _load_folder_view(folder_id)
    if query:
        references = get_references()
        references = [
            reference
            for reference in references
            if reference_matches(reference, query)
        ]
    return render_template(
        "index.html",
        folders=folders,
        active_folder=active_folder,
        references=references,
        query=query,
        error=None,
    )


@app.post("/folders")
def add_folder():
    base_name = request.form.get("folder_name", "").strip()
    if len(base_name) > MAX_FOLDER_NAME_LENGTH:
        abort(400)

    name = next_folder_name(base_name or DEFAULT_FOLDER_NAME)
    try:
        folder = create_folder(name)
        return redirect(url_for("index", folder=folder["id"]))
    except IntegrityError:
        db.session.rollback()
        abort(409)


@app.post("/folders/<int:folder_id>/rename")
def rename_folder_route(folder_id):
    base_name = request.form.get("folder_name", "").strip()
    if not base_name:
        return redirect(url_for("index", folder=folder_id))
    if len(base_name) > MAX_FOLDER_NAME_LENGTH:
        abort(400)

    name = next_folder_name(base_name, exclude_id=folder_id)
    try:
        renamed = rename_folder(folder_id, name)
    except IntegrityError:
        db.session.rollback()
        abort(409)

    if not renamed:
        abort(404)

    return redirect(url_for("index", folder=folder_id))


@app.post("/folders/<int:folder_id>/delete")
def delete_folder_route(folder_id):
    if not delete_folder(folder_id):
        abort(404)

    return redirect(url_for("index"))


@app.route("/references/new", methods=["GET", "POST"])
def new_reference():
    folders = get_folders()

    if request.method == "GET":
        folder_id = request.args.get("folder", type=int)
        folder = get_folder(folder_id) if folder_id is not None else None
        if folder is None and folders:
            folder = folders[0]
        return render_template(
            "new_reference.html",
            error=None,
            filled={"reference_type": "book"},
            folders=folders,
            folder=folder,
        )

    ref_type = request.form.get("reference_type", "book")
    folder_id = request.form.get("folder_id", type=int)
    folder = get_folder(folder_id) if folder_id is not None else None
    filled = request.form.to_dict()
    filled["reference_type"] = ref_type

    if ref_type not in REFERENCE_FIELDS:
        return render_template(
            "new_reference.html",
            error="Choose a valid reference type.",
            filled=filled,
            folders=folders,
            folder=folder,
        ), 400

    filled.update(read_reference_form(ref_type))
    error = validate_reference_form(ref_type, filled)

    if error:
        return render_template(
            "new_reference.html",
            error=error,
            filled=filled,
            folders=folders,
            folder=folder,
        ), 400

    try:
        target_folder = folder or get_or_create_default_folder()
        create_reference(
            ref_type,
            {**filled, "year": int(filled["year"])},
            target_folder["id"],
        )
        return redirect(url_for("index", folder=target_folder["id"]))

    except IntegrityError:
        db.session.rollback()
        return render_template(
            "new_reference.html",
            error="Citation key already exists.",
            filled=filled,
            folders=folders,
            folder=folder,
        ), 400


@app.route("/references/<ref_type>/<int:ref_id>/edit", methods=["GET", "POST"])
def edit_reference(ref_type, ref_id):
    if ref_type not in REFERENCE_FIELDS:
        abort(404)

    reference = get_reference(ref_type, ref_id)
    if reference is None:
        abort(404)

    folder = get_folder(reference["folder_id"])

    if request.method == "GET":
        return render_template(
            "edit_reference.html",
            ref_type=ref_type,
            error=None,
            filled=reference,
            folder=folder,
        )

    filled = read_reference_form(ref_type)
    error = validate_reference_form(ref_type, filled)
    if error:
        return render_template(
            "edit_reference.html",
            ref_type=ref_type,
            error=error,
            filled=filled,
            folder=folder,
        ), 400

    try:
        update_reference(ref_type, ref_id, {**filled, "year": int(filled["year"])})
        return redirect(url_for("index", folder=reference["folder_id"]))
    except IntegrityError:
        db.session.rollback()
        return render_template(
            "edit_reference.html",
            ref_type=ref_type,
            error="Citation key already exists.",
            filled=filled,
            folder=folder,
        ), 400


@app.post("/references/<ref_type>/<int:ref_id>/delete")
def delete_reference(ref_type, ref_id):
    try:
        reference = get_reference(ref_type, ref_id)
        deleted = remove_reference(ref_type, ref_id)
    except SQLAlchemyError:
        app.logger.exception("Could not delete reference %s/%s", ref_type, ref_id)
        db.session.rollback()
        try:
            folders, active_folder, references = _load_folder_view()
        except SQLAlchemyError:
            db.session.rollback()
            folders, active_folder, references = [], None, None

        return render_template(
            "index.html",
            folders=folders,
            active_folder=active_folder,
            references=references,
            error="Could not delete the reference. Please try again.",
        ), 500

    if not deleted:
        abort(404)

    return redirect(url_for("index", folder=reference["folder_id"]))


if getenv("TEST_ENV") == "true":
    @app.get("/seed_db")
    def seed_database():
        seed_db()
        return jsonify({"message": "db seeded"})

    @app.get("/reset_db")
    def reset_database():
        reset_db()
        return jsonify({"message": "db reset"})


if __name__ == "__main__":
    app.run(port=5001, host="0.0.0.0", debug=True)
