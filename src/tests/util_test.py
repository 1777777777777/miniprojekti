import unittest

from util import (
    DEFAULT_FOLDER_NAME,
    MAX_FIELD_LENGTHS,
    MAX_FOLDER_NAME_LENGTH,
    disambiguate_folder_name,
    extract_reference_fields,
    filter_references,
    is_valid_folder_name_length,
    normalize_publication_year,
    validate_reference_form,
)


class TestReferenceValidation(unittest.TestCase):
    def test_extract_reference_fields_trims_whitespace(self):
        raw = {
            "key": "  Knuth97 ",
            "author": " Donald E. Knuth ",
            "title": " TAOCP ",
            "year": " 1997 ",
            "publisher": " Addison-Wesley ",
            "pages": "",
        }
        self.assertEqual(
            extract_reference_fields("book", raw)["key"],
            "Knuth97",
        )
        self.assertEqual(extract_reference_fields("unknown", raw), {})

    def test_validate_reference_form_accepts_valid_references(self):
        book = {
            "key": "Knuth97",
            "author": "Knuth",
            "title": "TAOCP",
            "year": "1997",
            "publisher": "AW",
            "pages": "",
        }
        self.assertIsNone(validate_reference_form("book", book))

    def test_validate_reference_form_rejects_invalid_inputs(self):
        self.assertEqual(
            validate_reference_form("unknown", {}),
            "Choose a valid reference type.",
        )

        missing_booktitle = {
            "key": "VPL11",
            "author": "Vihavainen",
            "title": "Extreme Apprenticeship",
            "year": "2011",
            "booktitle": "",
            "pages": "",
        }
        self.assertEqual(
            validate_reference_form("inproceedings", missing_booktitle),
            "All required fields must be filled.",
        )

        too_long_key = {
            **missing_booktitle,
            "booktitle": "SIGCSE",
            "key": "K" * (MAX_FIELD_LENGTHS["key"] + 1),
        }
        self.assertEqual(
            validate_reference_form("inproceedings", too_long_key),
            "Maximum length for key is 100 characters.",
        )

        bad_year = {**missing_booktitle, "booktitle": "SIGCSE", "year": "0"}
        self.assertEqual(
            validate_reference_form("inproceedings", bad_year),
            "Publication year must be a positive number.",
        )

    def test_normalize_publication_year(self):
        self.assertEqual(normalize_publication_year("02024"), ("2024", None))
        self.assertEqual(
            normalize_publication_year("abc"),
            (None, "Publication year must be a positive number."),
        )
        self.assertEqual(
            normalize_publication_year("9223372036854775808"),
            (None, "Publication year is too large."),
        )


class TestSearchAndFolderUtils(unittest.TestCase):
    def test_filter_references_matches_case_insensitively(self):
        refs = [
            {"key": "Martin08", "author": "Robert C. Martin", "title": "Clean Code", "year": 2008},
            {"key": "Dijkstra68", "author": "Edsger Dijkstra", "title": "Go To", "year": 1968},
        ]
        self.assertEqual(len(filter_references(refs, "")), 2)
        self.assertEqual(
            [r["key"] for r in filter_references(refs, "clean")],
            ["Martin08"],
        )
        self.assertEqual(filter_references(refs, "nomatch"), [])

    def test_folder_name_validation_and_disambiguation(self):
        self.assertTrue(is_valid_folder_name_length("Thesis"))
        self.assertFalse(is_valid_folder_name_length("a" * (MAX_FOLDER_NAME_LENGTH + 1)))

        self.assertEqual(disambiguate_folder_name([], ""), DEFAULT_FOLDER_NAME)
        self.assertEqual(disambiguate_folder_name(["Thesis"], "Thesis"), "Thesis (2)")
        self.assertEqual(
            disambiguate_folder_name(["Thesis", "Thesis (2)"], "Thesis"),
            "Thesis (3)",
        )
