import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test"

from config import app, db  # pylint: disable=wrong-import-position
from db_helper import reset_db, setup_db  # pylint: disable=wrong-import-position
from bibtex_import import (  # pylint: disable=wrong-import-position
    BibTeXImportError,
    BibTeXParseError,
    UnsupportedBibTeXTypeError,
    convert_bibtex_entry,
    import_bibtex,
    parse_bibtex,
)
from repositories.folder_repository import (  # pylint: disable=wrong-import-position
    create_folder,
)
from repositories.reference_repository import (  # pylint: disable=wrong-import-position
    get_references,
)


class TestParseBibTeX(unittest.TestCase):
    def test_parses_entries_and_normalizes_type_and_field_names(self):
        entries = parse_bibtex(
            b"""@Book{FirstKey,
                title = {A {nested} title, with a comma},
                author = "Ada Lovelace",
                year = 1843,
            }
            @article(SecondKey, JOURNAL={Journal}, year=2024)"""
        )

        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0].entry_type, "book")
        self.assertEqual(entries[0].key, "FirstKey")
        self.assertEqual(
            entries[0].fields["title"],
            "A {nested} title, with a comma",
        )
        self.assertEqual(entries[1].fields["journal"], "Journal")

    def test_parses_comments_preambles_and_string_macros(self):
        entries = parse_bibtex(
            """% file comment
            @string{journalname = "Journal of"}
            @preamble{"ignored"}
            @comment{ignored}
            @article{MacroKey,
                title = journalname # { Computing},
                year = 2024
            }"""
        )

        self.assertEqual(entries[0].fields["title"], "Journal of Computing")

    def test_ignores_entry_type_mentioned_inside_comment(self):
        entries = parse_bibtex(
            """@comment{For example, @book entries can include a title.}
            @article{ActualEntry, title={Actual reference}}"""
        )

        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].key, "ActualEntry")

    def test_preserves_unknown_entry_types_for_model_validation(self):
        entries = parse_bibtex("@customtype{Custom, title={Example}}")

        self.assertEqual(entries[0].entry_type, "customtype")

    def test_converts_supported_entry_types_to_application_fields(self):
        examples = (
            (
                "@book{BookKey, author={Ada Lovelace}, title={A book}, "
                "year=1843, publisher={Press}, pages={1-10}, edition={2}}",
                {
                    "reference_type": "book",
                    "fields": {
                        "key": "BookKey",
                        "author": "Ada Lovelace",
                        "title": "A book",
                        "year": "1843",
                        "publisher": "Press",
                        "pages": "1-10",
                    },
                },
            ),
            (
                "@article{ArticleKey, author={Grace Hopper}, title={An article}, "
                "year=1952, journal={Computing}, pages={11-20}}",
                {
                    "reference_type": "article",
                    "fields": {
                        "key": "ArticleKey",
                        "author": "Grace Hopper",
                        "title": "An article",
                        "year": "1952",
                        "journal": "Computing",
                        "pages": "11-20",
                    },
                },
            ),
            (
                "@inproceedings{PaperKey, author={Alan Turing}, "
                "title={A paper}, year=1948, booktitle={Conference}}",
                {
                    "reference_type": "inproceedings",
                    "fields": {
                        "key": "PaperKey",
                        "author": "Alan Turing",
                        "title": "A paper",
                        "year": "1948",
                        "booktitle": "Conference",
                        "pages": "",
                    },
                },
            ),
        )
        for content, expected in examples:
            with self.subTest(content=content):
                entry = parse_bibtex(content)[0]
                self.assertEqual(convert_bibtex_entry(entry), expected)

    def test_conversion_rejects_unsupported_entry_types(self):
        entry = parse_bibtex("@customtype{Custom, title={Example}}")[0]

        with self.assertRaisesRegex(
            UnsupportedBibTeXTypeError,
            "customtype",
        ):
            convert_bibtex_entry(entry)

    def test_rejects_empty_or_malformed_content(self):
        invalid_contents = (
            "",
            "  % comment only",
            "@book{Broken, title={Not closed",
            "@book{UnknownMacro, title=undefinedmacro}",
            "@book{Valid, title={Example}}\n@book{Broken, title={Unclosed}\n",
        )
        for content in invalid_contents:
            with self.subTest(content=content):
                with self.assertRaises(BibTeXParseError):
                    parse_bibtex(content)

    def test_rejects_duplicate_citation_keys_and_non_utf8_bytes(self):
        with self.assertRaisesRegex(BibTeXParseError, "Duplicate citation key"):
            parse_bibtex("@book{Same, title={One}} @article{Same, title={Two}}")

        with self.assertRaisesRegex(BibTeXParseError, "UTF-8"):
            parse_bibtex(b"\xff")


class TestImportBibTeX(unittest.TestCase):
    def setUp(self):
        self.ctx = app.app_context()
        self.ctx.push()
        setup_db()
        reset_db()
        self.target_folder = create_folder("Import target")
        self.other_folder = create_folder("Other folder")

    def tearDown(self):
        db.session.remove()
        self.ctx.pop()

    def test_saves_supported_entries_in_the_selected_folder(self):
        result = import_bibtex(
            """@book{BookKey, author={Ada Lovelace}, title={A book},
                year=1843, publisher={Press}}
            @article{ArticleKey, author={Grace Hopper}, title={An article},
                year=1952, journal={Computing}, pages={11-20}}
            @inproceedings{PaperKey, author={Alan Turing}, title={A paper},
                year=1948, booktitle={Conference}}""",
            self.target_folder["id"],
        )

        self.assertEqual(result.imported_count, 3)
        self.assertEqual(result.failures, ())
        references = get_references(folder_id=self.target_folder["id"])
        self.assertEqual(
            [reference["key"] for reference in references],
            ["BookKey", "ArticleKey", "PaperKey"],
        )
        self.assertEqual(references[0]["year"], 1843)
        self.assertEqual(references[1]["journal"], "Computing")
        self.assertEqual(references[2]["booktitle"], "Conference")
        self.assertEqual(get_references(folder_id=self.other_folder["id"]), [])

    def test_skips_invalid_entries_and_reports_their_keys(self):
        result = import_bibtex(
            """@book{Valid, author={Ada Lovelace}, title={A book},
                year=1843, publisher={Press}}
            @article{MissingJournal, author={Grace Hopper}, title={An article},
                year=1952}
            @book{InvalidYear, author={Alan Turing}, title={A book},
                year={not a year}, publisher={Press}}
            @customtype{Unsupported, title={Unknown type}}""",
            self.target_folder["id"],
        )

        self.assertEqual(result.imported_count, 1)
        self.assertEqual(
            [(failure.key, failure.message) for failure in result.failures],
            [
                ("MissingJournal", "All required fields must be filled."),
                (
                    "InvalidYear",
                    "Publication year must be a positive number.",
                ),
                (
                    "Unsupported",
                    "Unsupported BibTeX entry type 'customtype'.",
                ),
            ],
        )
        references = get_references(folder_id=self.target_folder["id"])
        self.assertEqual([reference["key"] for reference in references], ["Valid"])

    def test_duplicate_keys_are_disambiguated_with_suffixes(self):
        content = (
            "@book{Shared, author={Ada Lovelace}, title={A book}, "
            "year=1843, publisher={Press}}"
        )
        for _ in range(3):
            result = import_bibtex(content, self.target_folder["id"])
            self.assertEqual(result.imported_count, 1)
            self.assertEqual(result.failures, ())

        references = get_references(folder_id=self.target_folder["id"])
        self.assertEqual(
            [reference["key"] for reference in references],
            ["Shared", "Shared_2", "Shared_3"],
        )

    def test_rejects_a_nonexistent_folder(self):
        with self.assertRaisesRegex(BibTeXImportError, "does not exist"):
            import_bibtex("@book{Book, title={A book}}", 999)


if __name__ == "__main__":
    unittest.main()
