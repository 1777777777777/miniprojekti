import json
import unittest
from io import BytesIO
from unittest.mock import patch

from crossref import (
    CrossrefLookupError,
    InvalidDOIError,
    UnsupportedReferenceTypeError,
    lookup_crossref_reference,
)


class CrossrefLookupTestCase(unittest.TestCase):
    def test_lookup_maps_article_and_normalizes_doi_url(self):
        payload = {
            "message": {
                "type": "journal-article",
                "author": [
                    {"given": "Ada", "family": "Lovelace"},
                    {"given": "Grace", "family": "Hopper"},
                ],
                "title": ["Analytical Engines"],
                "published-print": {"date-parts": [[1843, 1, 1]]},
                "container-title": ["Journal of Computing"],
                "page": "12-20",
            }
        }
        response_body = BytesIO(json.dumps(payload).encode("utf-8"))

        with patch("crossref.urlopen", return_value=response_body) as urlopen:
            reference = lookup_crossref_reference(
                "https://doi.org/10.1234/example"
            )

        self.assertEqual(reference["reference_type"], "article")
        self.assertEqual(
            reference["fields"],
            {
                "key": "AdaLovelace1843",
                "author": "Ada Lovelace and Grace Hopper",
                "title": "Analytical Engines",
                "year": "1843",
                "pages": "12-20",
                "journal": "Journal of Computing",
            },
        )
        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://api.crossref.org/works/10.1234/example",
        )

    def test_book_fields_are_extracted(self):
        payload = {
            "message": {
                "type": "book",
                "author": [{"given": "Mary", "family": "Shelley"}],
                "title": ["Frankenstein"],
                "published-print": {"date-parts": [[1818]]},
                "publisher": "Lackington",
            }
        }
        response_body = BytesIO(json.dumps(payload).encode("utf-8"))

        with patch("crossref.urlopen", return_value=response_body):
            reference = lookup_crossref_reference("10.1234/example")

        self.assertEqual(reference["reference_type"], "book")
        self.assertEqual(
            reference["fields"],
            {
                "key": "MaryShelley1818",
                "author": "Mary Shelley",
                "title": "Frankenstein",
                "year": "1818",
                "pages": "",
                "publisher": "Lackington",
            },
        )

    def test_proceedings_fields_are_extracted(self):
        payload = {
            "message": {
                "type": "proceedings-article",
                "author": [],
                "title": ["Proceedings paper"],
                "issued": {"date-parts": [[2024]]},
                "container-title": ["Example Conference"],
                "page": "1-8",
            }
        }
        response_body = BytesIO(json.dumps(payload).encode("utf-8"))

        with patch("crossref.urlopen", return_value=response_body):
            reference = lookup_crossref_reference("10.1234/example")

        self.assertEqual(reference["reference_type"], "inproceedings")
        self.assertEqual(
            reference["fields"],
            {
                "key": "Proceedingspaper2024",
                "author": "",
                "title": "Proceedings paper",
                "year": "2024",
                "pages": "1-8",
                "booktitle": "Example Conference",
            },
        )

    def test_author_names_allow_missing_given_or_family(self):
        payload = {
            "message": {
                "type": "journal-article",
                "author": [{"given": "Ada"}, {"family": "Lovelace"}],
                "title": ["Notes"],
                "issued": {"date-parts": [[1843]]},
                "container-title": ["Journal"],
            }
        }
        response_body = BytesIO(json.dumps(payload).encode("utf-8"))

        with patch("crossref.urlopen", return_value=response_body):
            reference = lookup_crossref_reference("10.1234/example")

        self.assertEqual(reference["fields"]["author"], "Ada and Lovelace")
        self.assertEqual(reference["fields"]["key"], "Ada1843")

    def test_missing_crossref_fields_are_empty(self):
        payload = {
            "message": {
                "type": "book",
                "title": ["A Book"],
            }
        }
        response_body = BytesIO(json.dumps(payload).encode("utf-8"))

        with patch("crossref.urlopen", return_value=response_body):
            reference = lookup_crossref_reference("10.1234/example")

        self.assertEqual(
            reference["fields"],
            {
                "key": "ABook",
                "author": "",
                "title": "A Book",
                "year": "",
                "pages": "",
                "publisher": "",
            },
        )

    def test_invalid_doi_is_rejected_without_request(self):
        with patch("crossref.urlopen") as urlopen:
            with self.assertRaises(InvalidDOIError):
                lookup_crossref_reference("not-a-doi")

        urlopen.assert_not_called()

    def test_unsupported_crossref_type_is_reported(self):
        payload = {"message": {"type": "dataset"}}
        response_body = BytesIO(json.dumps(payload).encode("utf-8"))

        with patch("crossref.urlopen", return_value=response_body):
            with self.assertRaises(UnsupportedReferenceTypeError):
                lookup_crossref_reference("10.1234/example")

    def test_network_errors_are_reported(self):
        with patch("crossref.urlopen", side_effect=TimeoutError):
            with self.assertRaises(CrossrefLookupError):
                lookup_crossref_reference("10.1234/example")
