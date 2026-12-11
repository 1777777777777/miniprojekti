"""Read and validate BibTeX file contents."""

from dataclasses import dataclass
from typing import TypedDict

import bibtexparser
from bibtexparser.bibdatabase import UndefinedString
from bibtexparser.bparser import BibTexParser
from bibtexparser.bibtexexpression import BibtexExpression
from sqlalchemy.exc import IntegrityError

from config import db
from repositories.folder_repository import get_folder
from repositories.reference_repository import create_reference, next_reference_key
from util import extract_reference_fields, validate_reference_form


BIBTEX_REFERENCE_TYPES = {
    "book": "book",
    "article": "article",
    "inproceedings": "inproceedings",
}


class BibTeXParseError(ValueError):
    """Raised when BibTeX input is malformed or cannot be decoded."""


class UnsupportedBibTeXTypeError(ValueError):
    """Raised when a BibTeX entry type is not supported by the application."""


class BibTeXImportError(RuntimeError):
    """Raised when imported references cannot be saved."""


# pylint: disable=too-few-public-methods
@dataclass(frozen=True)
class BibTeXEntry:
    """A parsed entry, ready for conversion to the application's model."""

    entry_type: str
    key: str
    fields: dict[str, str]


class BibTeXReference(TypedDict):
    """A reference in the shape used by the application's import workflows."""

    reference_type: str
    fields: dict[str, str]


@dataclass(frozen=True)
class BibTeXImportFailure:
    """An entry that could not be converted or saved."""

    key: str
    message: str


@dataclass(frozen=True)
class BibTeXImportResult:
    """Summary of a BibTeX import, including entries rejected individually."""

    imported_count: int
    failures: tuple[BibTeXImportFailure, ...]


def parse_bibtex(content: str | bytes) -> list[BibTeXEntry]:
    """Parse UTF-8 BibTeX content and reject malformed or empty input."""
    if isinstance(content, bytes):
        try:
            content = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise BibTeXParseError("BibTeX file must use UTF-8 encoding.") from error
    elif not isinstance(content, str):
        raise BibTeXParseError("BibTeX content must be text or UTF-8 bytes.")

    parser = BibTexParser(common_strings=True, ignore_nonstandard_types=False)
    try:
        database = bibtexparser.loads(content.lstrip("\ufeff"), parser=parser)
    except (BibtexExpression.ParseException, UndefinedString) as error:
        raise BibTeXParseError("The BibTeX content is malformed.") from error

    if any(
        line.lstrip().startswith("@")
        for comment in database.comments
        for line in comment.splitlines()
    ):
        raise BibTeXParseError("The BibTeX content contains an invalid entry.")
    if not database.entries:
        raise BibTeXParseError("The BibTeX content contains no entries.")

    entries = []
    seen_keys = set()
    for parsed_entry in database.entries:
        key = parsed_entry["ID"]
        if key.casefold() in seen_keys:
            raise BibTeXParseError(f"Duplicate citation key '{key}'.")
        seen_keys.add(key.casefold())

        fields = {
            name.casefold(): str(value)
            for name, value in parsed_entry.items()
            if name not in ("ID", "ENTRYTYPE")
        }
        entries.append(
            BibTeXEntry(
                entry_type=parsed_entry["ENTRYTYPE"].casefold(),
                key=key,
                fields=fields,
            )
        )

    return entries


def convert_bibtex_entry(entry: BibTeXEntry) -> BibTeXReference:
    """Convert a parsed BibTeX entry to the application's reference model."""
    reference_type = BIBTEX_REFERENCE_TYPES.get(entry.entry_type.casefold())
    if reference_type is None:
        raise UnsupportedBibTeXTypeError(
            f"Unsupported BibTeX entry type '{entry.entry_type}'."
        )

    fields = extract_reference_fields(
        reference_type,
        {"key": entry.key, **entry.fields},
    )
    return {"reference_type": reference_type, "fields": fields}


def import_bibtex(content: str | bytes, folder_id: int) -> BibTeXImportResult:
    """Save valid BibTeX entries in a folder and report rejected entries."""
    if get_folder(folder_id) is None:
        raise BibTeXImportError(f"Folder {folder_id} does not exist.")

    entries = parse_bibtex(content)
    failures = []
    imported_count = 0

    for entry in entries:
        try:
            reference = convert_bibtex_entry(entry)
        except UnsupportedBibTeXTypeError as error:
            failures.append(BibTeXImportFailure(entry.key, str(error)))
            continue

        fields = reference["fields"]
        validation_error = validate_reference_form(
            reference["reference_type"],
            fields,
        )
        if validation_error:
            failures.append(BibTeXImportFailure(entry.key, validation_error))
            continue

        fields["key"] = next_reference_key(fields["key"], folder_id)
        try:
            create_reference(
                reference["reference_type"],
                {**fields, "year": int(fields["year"])},
                folder_id,
            )
        except IntegrityError as error:
            db.session.rollback()
            raise BibTeXImportError(
                f"Could not save BibTeX entry '{entry.key}'."
            ) from error
        imported_count += 1

    return BibTeXImportResult(imported_count, tuple(failures))
