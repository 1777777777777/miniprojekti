import unittest

from bibtex_import import (
    BibTeXParseError,
    UnsupportedBibTeXTypeError,
    convert_bibtex_entry,
    parse_bibtex,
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


if __name__ == "__main__":
    unittest.main()
