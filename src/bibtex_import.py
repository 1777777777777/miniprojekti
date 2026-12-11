"""Read and validate BibTeX file contents."""

from dataclasses import dataclass

import bibtexparser
from bibtexparser.bibdatabase import UndefinedString
from bibtexparser.bparser import BibTexParser
from bibtexparser.bibtexexpression import BibtexExpression


class BibTeXParseError(ValueError):
    """Raised when BibTeX input is malformed or cannot be decoded."""


# pylint: disable=too-few-public-methods
@dataclass(frozen=True)
class BibTeXEntry:
    """A parsed entry, ready for conversion to the application's model."""

    entry_type: str
    key: str
    fields: dict[str, str]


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
