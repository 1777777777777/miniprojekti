DEFAULT_FOLDER_NAME = "Project folder"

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
    "pages",
)


def extract_reference_fields(ref_type, form_data):
    fields = REFERENCE_FIELDS.get(ref_type, ())
    return {field: str(form_data.get(field, "") or "").strip() for field in fields}


def normalize_publication_year(raw_year):
    year = str(raw_year or "").strip()
    normalized = year.lstrip("0") if year.isascii() and year.isdecimal() else ""
    # removes leading zeroes from the year number
    if not normalized:
        return None, "Publication year must be a positive number."

    if len(normalized) > len(SQLITE_MAX_INTEGER) or (
        len(normalized) == len(SQLITE_MAX_INTEGER)
        and normalized > SQLITE_MAX_INTEGER
    ):
        return None, "Publication year is too large."

    return normalized, None


def validate_reference_form(ref_type, filled):
    if ref_type not in REFERENCE_FIELDS:
        return "Choose a valid reference type."

    if any(not filled.get(field) for field in REQUIRED_FIELDS[ref_type]):
        return "All required fields must be filled."

    for field in REFERENCE_FIELDS[ref_type]:
        max_len = MAX_FIELD_LENGTHS.get(field)
        if max_len and len(filled.get(field, "")) > max_len:
            return f"Maximum length for {field} is {max_len} characters."

    normalized_year, year_error = normalize_publication_year(filled.get("year", ""))
    if year_error:
        return year_error

    filled["year"] = normalized_year
    return None


def reference_matches(reference, query):
    words = query.strip().casefold().split()

    searchable_text = " ".join(
        str(reference.get(field, "") or "")
        for field in SEARCHABLE_FIELDS
    ).casefold()

    return all(word in searchable_text for word in words)


def filter_references(references, query):
    clean_query = query.strip()
    if not clean_query:
        return list(references) # by default, returns all references if the search query is empty

    return [
        reference
        for reference in references
        if reference_matches(reference, clean_query)
    ] # returns a list of references that match the search query


def is_valid_folder_name_length(folder_name):
    return len(folder_name.strip()) <= MAX_FOLDER_NAME_LENGTH


def disambiguate_folder_name(existing_names, base_name=DEFAULT_FOLDER_NAME):
    clean_base = base_name.strip() or DEFAULT_FOLDER_NAME
    existing = set(existing_names)
    if clean_base not in existing:
        return clean_base

    suffix = 2
    while f"{clean_base} ({suffix})" in existing:
        suffix += 1 # increments the suffix number until a unique folder name is found
    return f"{clean_base} ({suffix})"
