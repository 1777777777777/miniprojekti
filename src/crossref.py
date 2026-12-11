import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$", re.IGNORECASE)
DOI_PREFIX_PATTERN = re.compile(
    r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)",
    re.IGNORECASE,
)

CROSSREF_REFERENCE_TYPES = {
    "book": "book",
    "journal-article": "article",
    "proceedings-article": "inproceedings",
}


class InvalidDOIError(Exception):
    pass


class DOINotFoundError(Exception):
    pass


class UnsupportedReferenceTypeError(Exception):
    pass


class CrossrefLookupError(Exception):
    pass


def _normalize_doi(raw_doi):
    if not isinstance(raw_doi, str):
        raise InvalidDOIError

    doi = DOI_PREFIX_PATTERN.sub("", raw_doi.strip(), count=1)
    # Removes the DOI prefix if it exists
    if not DOI_PATTERN.fullmatch(doi):
        raise InvalidDOIError

    return doi


def _first_text(value):
    if isinstance(value, str):
        return value.strip()

    if isinstance(value, list):
        for item in value:
            if isinstance(item, str) and item.strip():
                return item.strip() # returns the first non-empty string in the list

    return ""


def _author_names(authors):
    if not isinstance(authors, list):
        return []

    names = []
    for author in authors:
        if not isinstance(author, dict):
            continue

        name = _first_text(author.get("name")) # retrieves the full name of the author if it exists
        if not name:
            name = " ".join(
                part
                for part in (
                    _first_text(author.get("given")),
                    _first_text(author.get("family")),
                )
                if part
            ) # otherwise, tries to construct the name from the given and family names
        if name:
            names.append(name) # adds all names together to a list, provided they exist

    return names


def _publication_year(message):
    for field in ("published-print", "published-online", "issued"):
        # looks through the publication date fields in order of preference
        publication_date = message.get(field)
        # retrieves the publication date field from the message
        if not isinstance(publication_date, dict):
            continue

        date_parts = publication_date.get("date-parts")
        if not isinstance(date_parts, list) or not date_parts:
            continue
        first_date = date_parts[0]
        # the first date part is usually a list of integers representing the year, month, and day
        if not isinstance(first_date, list) or not first_date:
            continue

        year = str(first_date[0])
        if year.isascii() and year.isdecimal() and int(year) > 0:
            return year # returns the first valid year found in the publication date fields

    return ""


def _citation_key(author_names, title, year):
    source = author_names[0] if author_names else title
    # uses the first author's name if it exists, otherwise uses the title
    key_source = "".join(character for character in source if character.isalnum())
    # removes all non-alphanumeric characters from the source
    year_suffix = year[:100]
    # adds the year as a suffix to the key
    key_source = key_source[:100 - len(year_suffix)] or "Reference"
    # ensures that key is maximum 100 chars
    return f"{key_source}{year_suffix}"


def _map_crossref_work(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("message"), dict):
        raise CrossrefLookupError("Crossref returned an invalid response.")

    message = payload["message"]
    crossref_type = message.get("type")
    if not isinstance(crossref_type, str):
        raise CrossrefLookupError("Crossref returned an invalid response.")

    reference_type = CROSSREF_REFERENCE_TYPES.get(crossref_type)
    if reference_type is None:
        raise UnsupportedReferenceTypeError

    authors = message.get("author")
    author_names = _author_names(authors)
    title = _first_text(message.get("title"))
    year = _publication_year(message)

    fields = {
        "author": " and ".join(author_names),
        "title": title,
        "year": year,
        "pages": _first_text(message.get("page")),
    }

    if reference_type == "book":
        fields["publisher"] = _first_text(message.get("publisher"))
    elif reference_type == "article":
        fields["journal"] = _first_text(message.get("container-title"))
    else:
        fields["booktitle"] = _first_text(message.get("container-title"))

    fields["key"] = _citation_key(author_names, title, year)
    return {"reference_type": reference_type, "fields": fields}


def lookup_crossref_reference(raw_doi):
    doi = _normalize_doi(raw_doi)
    url = f"https://api.crossref.org/works/{quote(doi, safe='/')}"
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "miniprojekti/0.1",
        },
    )

    try:
        with urlopen(request, timeout=10) as response:
            # tries to retrieve the reference data from Crossref API
            payload = json.load(response)
    except HTTPError as error:
        if error.code == 404:
            raise DOINotFoundError from error
        raise CrossrefLookupError(
            "Crossref could not retrieve the DOI."
        ) from error
    except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as error:
        raise CrossrefLookupError(
            "Crossref could not be reached or returned invalid data."
        ) from error

    return _map_crossref_work(payload)
