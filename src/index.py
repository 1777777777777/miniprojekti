from pathlib import Path
from os import getenv

from flask import (
    Response,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from config import app, db
from bibtex_import import BibTeXImportError, BibTeXParseError, import_bibtex
from crossref import (
    CrossrefLookupError,
    DOINotFoundError,
    InvalidDOIError,
    UnsupportedReferenceTypeError,
    lookup_crossref_reference,
)
from db_helper import reset_db, seed_db
from repositories.folder_repository import (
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
    get_references_by_ids,
    move_references,
    next_reference_key,
    remove_reference,
    remove_references,
    update_reference,
)
from util import (
    DEFAULT_FOLDER_NAME,
    REFERENCE_FIELDS,
    extract_reference_fields,
    filter_references,
    is_valid_folder_name_length,
    validate_reference_form,
)

def _load_folder_view(selected_folder_id=None):
    folders = get_folders()
    active_folder = None
    if selected_folder_id is not None:
        active_folder = next(
            (folder for folder in folders if folder["id"] == selected_folder_id),
            None,
        ) # finds the activated folder based of the id
    if active_folder is None and folders:
        active_folder = folders[0]
        # set the first folder as active by default if no other fodler is selected

    references = (
        get_references(folder_id=active_folder["id"])
        if active_folder is not None
        else []
    )
    return folders, active_folder, references


def _bibtex_escape(value):
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(character, character) for character in str(value))


def _format_bibtex(reference):
    fields = ["author", "title", "year"]
    type_field = {
        "book": "publisher",
        "article": "journal",
        "inproceedings": "booktitle",
    }[reference["ref_type"]]
    fields.append(type_field)
    if reference.get("pages"):
        fields.append("pages")

    lines = [f"@{reference['ref_type']}{{{reference['key']},"]
    lines.extend(
        f"  {field} = {{{_bibtex_escape(reference[field])}}},"
        for field in fields
    )
    lines[-1] = lines[-1].removesuffix(",")
    lines.append("}")
    return "\n".join(lines) + "\n"


@app.get("/")
def index():
    folder_id = request.args.get("folder", type=int)
    query = request.args.get("query", "").strip()
    selected_type = request.args.get("ref_type", "all")

    folders, active_folder, references = _load_folder_view(folder_id)

    # Search and type filtering cover all folders.
    if query or selected_type != "all":
        references = get_references()

    # Apply text search.
    if query:
        references = filter_references(references, query)

    # Apply reference-type filter.
    if selected_type in REFERENCE_FIELDS:
        references = [
            reference
            for reference in references
            if reference["ref_type"] == selected_type
        ]
    else:
        selected_type = "all"

    search_active = bool(query) or selected_type != "all"

    return render_template(
        "index.html",
        folders=folders,
        active_folder=active_folder,
        references=references,
        query=query,
        selected_type=selected_type,
        search_active=search_active,
        error=None,
    )


@app.post("/folders")
def add_folder():
    base_name = request.form.get("folder_name", "").strip()
    if not is_valid_folder_name_length(base_name):
        abort(400)

    name = next_folder_name(base_name or DEFAULT_FOLDER_NAME)
    # Adds a suffix to the folder name if it already exists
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
        # redirects back if the new name is empty
    if not is_valid_folder_name_length(base_name):
        abort(400)

    name = next_folder_name(base_name, exclude_id=folder_id)
    # Adds a suffix to the folder name if it already exists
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
            # set the first folder as active by default if no other fodler is selected
        return render_template(
            "new_reference.html",
            error=None,
            filled={"reference_type": "book"},
            folders=folders,
            folder=folder,
        )

    ref_type = request.form.get("reference_type", "book")
    if ref_type not in REFERENCE_FIELDS:
        return render_template(
            "new_reference.html",
            error="Choose a valid reference type.",
            filled={"reference_type": "book"},
            folders=folders,
            folder=None,
        ), 400
    folder_id = request.form.get("folder_id", type=int)
    folder = get_folder(folder_id) if folder_id is not None else None
    filled = request.form.to_dict()
    # Retrieves the form data submitted by the user and converts it into a dictionary
    filled["reference_type"] = ref_type

    filled.update(extract_reference_fields(ref_type, request.form))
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


@app.post("/references/lookup-doi")
def lookup_doi():
    payload = request.get_json(silent=True)
    validation_error = None
    folder_id = None
    if not isinstance(payload, dict):
        validation_error = "Enter a valid DOI."
    else:
        folder_id = payload.get("folder_id")
    if validation_error is None and folder_id is not None:
        if (
            isinstance(folder_id, bool)
            or not isinstance(folder_id, int)
            or get_folder(folder_id) is None
        ):
            validation_error = "Choose a valid project folder."
    if validation_error:
        return jsonify(error=validation_error), 400

    try:
        reference = lookup_crossref_reference(payload.get("doi"))
        # Looks up the reference data
    except InvalidDOIError:
        return jsonify(error="Enter a valid DOI."), 400
    except DOINotFoundError:
        return jsonify(error="DOI was not found in Crossref."), 404
    except UnsupportedReferenceTypeError:
        return jsonify(error="Crossref returned an unsupported reference type."), 422
    except CrossrefLookupError:
        app.logger.exception("Crossref DOI lookup failed")
        return jsonify(
            error="Could not retrieve the DOI from Crossref. Please try again."
        ), 502

    reference["fields"]["key"] = next_reference_key(
        reference["fields"]["key"],
        folder_id,
    ) # Adds a suffix to the reference key if it already exists in the folder
    return jsonify(reference)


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

    filled = extract_reference_fields(ref_type, request.form)
    # Retrieves the data submitted by the user and converts it into a dictionary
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
        return redirect(url_for("index", folder=reference["folder_id"])) # Redirects to folder page
    except IntegrityError:
        db.session.rollback()
        return render_template(
            "edit_reference.html",
            ref_type=ref_type,
            error="Citation key already exists.",
            filled=filled,
            folder=folder,
        ), 400


@app.get("/folders/<int:folder_id>/bibtex")
def download_folder_bibtex(folder_id):
    folder = get_folder(folder_id)
    if folder is None:
        abort(404)

    references = get_references(folder_id=folder_id)
    bibtex = "\n".join(_format_bibtex(reference).rstrip() for reference in references)
    # Separates the references with a newline character and formats them into BibTeX format
    if bibtex:
        bibtex += "\n"

    return Response(
        bibtex,
        mimetype="application/x-bibtex",
        headers={"Content-Disposition": f'attachment; filename="{folder["name"]}.bib"'},
    )


@app.post("/folders/<int:folder_id>/bibtex/import")
def import_folder_bibtex(folder_id):
    """Import BibTeX references into a folder."""
    if get_folder(folder_id) is None:
        abort(404)

    uploaded_file = request.files.get("bibtex_file")
    if uploaded_file is None or not uploaded_file.filename:
        flash("Choose a BibTeX file to import.", "error")
        return redirect(url_for("index", folder=folder_id))

    if Path(uploaded_file.filename).suffix.casefold() != ".bib":
        flash("Choose a file with the .bib extension.", "error")
        return redirect(url_for("index", folder=folder_id))

    try:
        result = import_bibtex(uploaded_file.read(), folder_id)
    except BibTeXParseError as error:
        flash(str(error), "error")
    except BibTeXImportError as error:
        app.logger.exception("BibTeX import failed while saving references")
        flash(str(error), "error")
    else:
        if result.failures:
            failures = [
                f"{failure.key}: {failure.message}"
                for failure in result.failures[:5]
            ]
            omitted_count = len(result.failures) - len(failures)
            if omitted_count:
                failures.append(f"{omitted_count} more entries were skipped.")
            reference_label = (
                "reference" if result.imported_count == 1 else "references"
            )
            flash(
                f"Imported {result.imported_count} {reference_label}. "
                f"Skipped {len(result.failures)} entries: {'; '.join(failures)}",
                "warning",
            )
        else:
            reference_label = (
                "reference" if result.imported_count == 1 else "references"
            )
            flash(
                f"Imported {result.imported_count} {reference_label}.",
                "success",
            )

    return redirect(url_for("index", folder=folder_id))


@app.post("/references/move")
def move_references_route():
    payload = request.get_json(silent=True)
    raw_ids = payload.get("reference_ids") if isinstance(payload, dict) else None
    target_folder_id = payload.get("target_folder_id") if isinstance(payload, dict) else None

    valid_ids = isinstance(raw_ids, list) and raw_ids and all(isinstance(i, int) for i in raw_ids)
    if not valid_ids or not isinstance(target_folder_id, int):
        return jsonify(error="Select at least one reference and a target folder."), 400

    if get_folder(target_folder_id) is None:
        return jsonify(error="Target folder was not found."), 404

    if not get_references_by_ids(raw_ids):
        return jsonify(error="References were not found."), 404

    try:
        moved = move_references(raw_ids, target_folder_id)
    except SQLAlchemyError:
        app.logger.exception("Could not move references to folder %s", target_folder_id)
        db.session.rollback()
        return jsonify(error="Could not move references. Please try again."), 500

    return jsonify(moved=moved, target_folder_id=target_folder_id)


@app.post("/references/delete")
def delete_references_route():
    payload = request.get_json(silent=True)
    raw_ids = payload.get("reference_ids") if isinstance(payload, dict) else None

    valid_ids = (
        isinstance(raw_ids, list)
        and bool(raw_ids)
        and all(isinstance(i, int) and not isinstance(i, bool) for i in raw_ids)
    )
    if not valid_ids:
        return jsonify(error="Select at least one reference to delete."), 400

    if not get_references_by_ids(raw_ids):
        return jsonify(error="References were not found."), 404

    try:
        deleted = remove_references(raw_ids)
    except SQLAlchemyError:
        app.logger.exception("Could not delete references %s", raw_ids)
        db.session.rollback()
        return jsonify(error="Could not delete references. Please try again."), 500

    return jsonify(deleted=deleted)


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
