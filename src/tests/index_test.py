import os
import unittest
from io import BytesIO
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test"

from sqlalchemy import text  # pylint: disable=wrong-import-position

from config import app, db  # pylint: disable=wrong-import-position
from crossref import (  # pylint: disable=wrong-import-position
    CrossrefLookupError,
    DOINotFoundError,
    InvalidDOIError,
)
from db_helper import reset_db, seed_db, setup_db  # pylint: disable=wrong-import-position
from repositories.folder_repository import create_folder  # pylint: disable=wrong-import-position
from repositories.reference_repository import create_reference  # pylint: disable=wrong-import-position
import index  # noqa: F401, pylint: disable=unused-import,wrong-import-position


class IndexRouteTestCase(unittest.TestCase):
    def setUp(self):
        self.ctx = app.app_context()
        self.ctx.push()
        setup_db()
        reset_db()
        self.client = app.test_client()

    def _seed_and_get_martin_id(self):
        seed_db()
        return db.session.execute(
            text("SELECT id FROM reference_items WHERE key = 'Martin08'")
        ).scalar()

    def tearDown(self):
        db.session.remove()
        self.ctx.pop()


class TestIndexRoutes(IndexRouteTestCase):
    def test_index_empty_db(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"0 references", response.data)
        self.assertIn(b"No references yet.", response.data)

    def test_index_seeded_db(self):
        seed_db()
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"4 references", response.data)
        self.assertIn(b"Martin08", response.data)

    def test_new_reference_page(self):
        response = self.client.get("/references/new")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<label for="doi">DOI (optional)</label>', response.data)
        self.assertIn(b'<input id="doi" name="doi" type="text"', response.data)
        self.assertIn(b'id="doi-search"', response.data)

    def test_create_reference_valid(self):
        response = self.client.post(
            "/references/new",
            data={
                "key": "Knuth97",
                "author": "Donald E. Knuth",
                "title": "The Art of Computer Programming",
                "year": "1997",
                "publisher": "Addison-Wesley",
                "pages": "1-10",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"1 reference", response.data)
        self.assertIn(b"Knuth97", response.data)

    def test_doi_lookup_returns_crossref_reference_fields(self):
        reference = {
            "reference_type": "article",
            "fields": {
                "key": "AdaLovelace1843",
                "author": "Ada Lovelace",
                "title": "Analytical Engines",
                "year": "1843",
                "journal": "Journal of Computing",
                "pages": "12-20",
            },
        }
        with patch("index.lookup_crossref_reference", return_value=reference):
            response = self.client.post(
                "/references/lookup-doi",
                json={"doi": "10.1234/example"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), reference)

    def test_doi_lookup_returns_not_found_error(self):
        with patch(
            "index.lookup_crossref_reference",
            side_effect=DOINotFoundError,
        ):
            response = self.client.post(
                "/references/lookup-doi",
                json={"doi": "10.1234/missing"},
            )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.get_json(),
            {"error": "DOI was not found in Crossref."},
        )

    def test_doi_lookup_returns_invalid_doi_error(self):
        with patch(
            "index.lookup_crossref_reference",
            side_effect=InvalidDOIError,
        ):
            response = self.client.post(
                "/references/lookup-doi",
                json={"doi": "invalid"},
            )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json(), {"error": "Enter a valid DOI."})

    def test_doi_lookup_suggests_unique_key_in_selected_folder(self):
        folder = create_folder("Citations")
        create_reference(
            "book",
            {
                "key": "AdaLovelace1843",
                "author": "Ada Lovelace",
                "title": "Notes",
                "year": 1843,
                "publisher": "Example",
            },
            folder["id"],
        )
        reference = {
            "reference_type": "book",
            "fields": {
                "key": "AdaLovelace1843",
                "author": "Ada Lovelace",
                "title": "Notes",
                "year": "1843",
                "publisher": "Example",
            },
        }

        with patch("index.lookup_crossref_reference", return_value=reference):
            response = self.client.post(
                "/references/lookup-doi",
                json={"doi": "10.1234/example", "folder_id": folder["id"]},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json()["fields"]["key"],
            "AdaLovelace1843_2",
        )

    def test_doi_lookup_returns_crossref_error(self):
        with patch(
            "index.lookup_crossref_reference",
            side_effect=CrossrefLookupError,
        ):
            response = self.client.post(
                "/references/lookup-doi",
                json={"doi": "10.1234/example"},
            )

        self.assertEqual(response.status_code, 502)
        self.assertIn("Crossref", response.get_json()["error"])

    def test_create_reference_missing_required_field(self):
        response = self.client.post(
            "/references/new",
            data={
                "key": "Knuth97",
                "author": "",
                "title": "TAOCP",
                "year": "1997",
                "publisher": "AW",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"All required fields must be filled.", response.data)

    def test_create_reference_invalid_year(self):
        response = self.client.post(
            "/references/new",
            data={
                "key": "Knuth97",
                "author": "Knuth",
                "title": "TAOCP",
                "year": "0",
                "publisher": "AW",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Publication year must be a positive number.", response.data)

    def test_create_reference_duplicate_key(self):
        seed_db()
        response = self.client.post(
            "/references/new",
            data={
                "key": "Martin08",
                "author": "A",
                "title": "B",
                "year": "2020",
                "publisher": "C",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Citation key already exists.", response.data)

    def test_edit_reference_page_prefills_existing_values(self):
        ref_id = self._seed_and_get_martin_id()

        response = self.client.get(f"/references/book/{ref_id}/edit")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Edit book reference", response.data)
        self.assertIn(b'value="Martin08"', response.data)
        self.assertIn(b'value="Robert C. Martin"', response.data)
        self.assertIn(b'value="2008"', response.data)

    def test_download_folder_bibtex(self):
        self._seed_and_get_martin_id()
        folder_id = db.session.execute(
            text("SELECT id FROM folders WHERE name = 'Project folder'")
        ).scalar()
        other_folder = create_folder("Other folder")
        create_reference(
            "book",
            {
                "key": "OtherBook",
                "author": "Other Author",
                "title": "Other Title",
                "year": 2020,
                "publisher": "Other Publisher",
            },
            other_folder["id"],
        )

        response = self.client.get(f"/folders/{folder_id}/bibtex")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/x-bibtex")
        self.assertIn(
            "attachment; filename=\"Project folder.bib\"",
            response.headers["Content-Disposition"],
        )
        bibtex = response.get_data(as_text=True)
        self.assertIn("@book{Martin08,", bibtex)
        self.assertIn("@book{Gamma94,", bibtex)
        self.assertIn("@book{Fowler99,", bibtex)
        self.assertIn("@book{Thomas19,", bibtex)
        self.assertNotIn("OtherBook", bibtex)

        folder_page = self.client.get(f"/?folder={folder_id}")
        self.assertIn(b"Create BibTeX file", folder_page.data)
        self.assertIn(b"+ Add reference", folder_page.data)
        self.assertIn(b'form class="bibtex-import-form"', folder_page.data)
        self.assertIn(b'name="bibtex_file"', folder_page.data)
        self.assertNotIn(b"data-bibtex-url", folder_page.data)

    def test_import_bibtex_route_saves_uploaded_file_to_selected_folder(self):
        folder = create_folder("Import target")
        response = self.client.post(
            f"/folders/{folder['id']}/bibtex/import",
            data={
                "bibtex_file": (
                    BytesIO(
                        b"@article{Imported, author={Ada Lovelace}, "
                        b"title={A paper}, year=1843, journal={Example}}"
                    ),
                    "references.bib",
                )
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Imported 1 reference.", response.data)
        self.assertIn(b"Imported", response.data)
        imported = db.session.execute(
            text(
                "SELECT key FROM reference_items WHERE folder_id = :folder_id"
            ),
            {"folder_id": folder["id"]},
        ).scalar()
        self.assertEqual(imported, "Imported")

    def test_import_bibtex_route_reports_partial_import_failures(self):
        folder = create_folder("Import target")
        response = self.client.post(
            f"/folders/{folder['id']}/bibtex/import",
            data={
                "bibtex_file": (
                    BytesIO(
                        b"""@book{Valid, author={Ada Lovelace}, title={A book},
                        year=1843, publisher={Press}}
                        @article{MissingJournal, author={Grace Hopper},
                        title={An article}, year=1952}"""
                    ),
                    "references.bib",
                )
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Imported 1 reference.", response.data)
        self.assertIn(b"Skipped 1 entries", response.data)
        self.assertIn(b"MissingJournal", response.data)
        self.assertIn(b"All required fields must be filled.", response.data)

    def test_import_bibtex_route_rejects_non_bib_files(self):
        folder = create_folder("Import target")
        response = self.client.post(
            f"/folders/{folder['id']}/bibtex/import",
            data={
                "bibtex_file": (
                    BytesIO(b"@book{Book, title={A book}}"),
                    "references.txt",
                )
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Choose a file with the .bib extension.", response.data)
        self.assertEqual(
            db.session.execute(text("SELECT COUNT(*) FROM reference_items")).scalar(),
            0,
        )

    def test_import_bibtex_route_requires_a_file(self):
        folder = create_folder("Import target")
        response = self.client.post(
            f"/folders/{folder['id']}/bibtex/import",
            data={},
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Choose a BibTeX file to import.", response.data)

    def test_import_bibtex_route_reports_parse_errors(self):
        folder = create_folder("Import target")
        response = self.client.post(
            f"/folders/{folder['id']}/bibtex/import",
            data={
                "bibtex_file": (BytesIO(b""), "empty.bib"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"The BibTeX content contains no entries.", response.data)
        self.assertIn(b'role="alert"', response.data)

    def test_import_bibtex_route_rejects_duplicate_keys_in_file(self):
        folder = create_folder("Import target")
        response = self.client.post(
            f"/folders/{folder['id']}/bibtex/import",
            data={
                "bibtex_file": (
                    BytesIO(
                        b"@book{Same, title={One}} "
                        b"@article{Same, title={Two}}"
                    ),
                    "references.bib",
                )
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Duplicate citation key", response.data)
        self.assertEqual(
            db.session.execute(
                text(
                    "SELECT COUNT(*) FROM reference_items "
                    "WHERE folder_id = :folder_id"
                ),
                {"folder_id": folder["id"]},
            ).scalar(),
            0,
        )

    def test_import_bibtex_route_returns_404_for_missing_folder(self):
        response = self.client.post(
            "/folders/999/bibtex/import",
            data={},
        )

        self.assertEqual(response.status_code, 404)

    def test_edit_reference_page_returns_404_for_nonexistent_reference(self):
        response = self.client.get("/references/book/999/edit")
        self.assertEqual(response.status_code, 404)

    def test_edit_reference_valid_updates_database(self):
        ref_id = self._seed_and_get_martin_id()

        response = self.client.post(
            f"/references/book/{ref_id}/edit",
            data={
                "key": "Martin08_v2",
                "author": "Robert C. Martin",
                "title": "Clean Code 2nd Edition",
                "year": "2009",
                "publisher": "Prentice Hall",
                "pages": "50",
            },
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Martin08_v2", response.data)
        self.assertIn(b"Clean Code 2nd Edition", response.data)

    def test_edit_reference_missing_field_preserves_user_input(self):
        ref_id = self._seed_and_get_martin_id()

        response = self.client.post(
            f"/references/book/{ref_id}/edit",
            data={
                "key": "EditedKey",
                "author": "",
                "title": "Edited Title",
                "year": "2015",
                "publisher": "Edited Publisher",
                "pages": "10",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"All required fields must be filled.", response.data)
        self.assertIn(b'value="EditedKey"', response.data)
        self.assertIn(b'value="Edited Title"', response.data)

    def test_edit_reference_duplicate_key_shows_error(self):
        ref_id = self._seed_and_get_martin_id()

        response = self.client.post(
            f"/references/book/{ref_id}/edit",
            data={
                "key": "Gamma94",
                "author": "Robert C. Martin",
                "title": "Clean Code",
                "year": "2008",
                "publisher": "Prentice Hall",
                "pages": "42",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Citation key already exists.", response.data)
        self.assertIn(b'value="Gamma94"', response.data)

    def test_create_article_reference_valid(self):
        response = self.client.post(
            "/references/new",
            data={
                "reference_type": "article",
                "key": "Dijkstra68",
                "author": "Edsger W. Dijkstra",
                "title": "Go To Statement Considered Harmful",
                "year": "1968",
                "journal": "Communications of the ACM",
                "pages": "147-148",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"1 reference", response.data)
        self.assertIn(b'<span class="reference-type article">ARTICLE</span>', response.data)
        self.assertIn(b"<dt>Journal</dt><dd>Communications of the ACM</dd>", response.data)
        self.assertNotIn(b"<dt>Publisher</dt>", response.data)

        row = db.session.execute(
            text("SELECT * FROM reference_items WHERE key = 'Dijkstra68'")
        ).mappings().first()
        self.assertIsNotNone(row)
        self.assertEqual(row["author"], "Edsger W. Dijkstra")
        self.assertEqual(row["title"], "Go To Statement Considered Harmful")
        self.assertEqual(row["year"], 1968)
        self.assertEqual(row["journal"], "Communications of the ACM")
        self.assertEqual(row["pages"], "147-148")

        book_count = db.session.execute(
            text("SELECT COUNT(*) FROM reference_items WHERE ref_type = 'book'")
        ).scalar()
        self.assertEqual(book_count, 0)

    def test_create_article_reference_missing_required_field(self):
        response = self.client.post(
            "/references/new",
            data={
                "reference_type": "article",
                "key": "Dijkstra68",
                "author": "Edsger W. Dijkstra",
                "title": "Go To Statement Considered Harmful",
                "year": "1968",
                "journal": "",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"All required fields must be filled.", response.data)
        article_count = db.session.execute(
            text("SELECT COUNT(*) FROM reference_items WHERE ref_type = 'article'")
        ).scalar()
        self.assertEqual(article_count, 0)

    def test_create_reference_invalid_type(self):
        response = self.client.post(
            "/references/new",
            data={
                "reference_type": "invalid_type",
                "key": "Key1",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Choose a valid reference type.", response.data)

    def test_edit_article_reference_valid_updates_database(self):
        self.client.post(
            "/references/new",
            data={
                "reference_type": "article",
                "key": "Dijkstra68",
                "author": "Edsger W. Dijkstra",
                "title": "Go To Statement Considered Harmful",
                "year": "1968",
                "journal": "CACM",
                "pages": "147-148",
            },
        )
        ref_id = db.session.execute(
            text("SELECT id FROM reference_items WHERE key = 'Dijkstra68'")
        ).scalar()

        get_response = self.client.get(f"/references/article/{ref_id}/edit")
        self.assertEqual(get_response.status_code, 200)
        self.assertIn(b"Edit article reference", get_response.data)

        post_response = self.client.post(
            f"/references/article/{ref_id}/edit",
            data={
                "key": "Dijkstra68_v2",
                "author": "Edsger W. Dijkstra",
                "title": "Go To Statement Considered Harmful",
                "year": "1968",
                "journal": "Communications of the ACM",
                "pages": "147-148",
            },
            follow_redirects=True,
        )
        self.assertEqual(post_response.status_code, 200)
        self.assertIn(b"Dijkstra68_v2", post_response.data)
        self.assertIn(b"Communications of the ACM", post_response.data)

    def test_edit_reference_unknown_type_returns_404(self):
        response = self.client.get("/references/unknown/1/edit")
        self.assertEqual(response.status_code, 404)


class TestReferenceMutationRoutes(IndexRouteTestCase):
    def test_delete_reference_removes_book_and_redirects(self):
        seed_db()
        ref_id = db.session.execute(
            text("SELECT id FROM reference_items WHERE key = 'Martin08'")
        ).scalar()

        response = self.client.post(
            f"/references/book/{ref_id}/delete",
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(b"Martin08", response.data)
        row = db.session.execute(
            text("SELECT * FROM reference_items WHERE id = :id"),
            {"id": ref_id},
        ).first()
        self.assertIsNone(row)

    def test_delete_reference_returns_404_for_unknown_type(self):
        response = self.client.post("/references/unknown/1/delete")
        self.assertEqual(response.status_code, 404)

    def test_delete_reference_returns_404_for_nonexistent_reference(self):
        response = self.client.post("/references/book/999/delete")
        self.assertEqual(response.status_code, 404)

    def test_delete_reference_shows_error_and_preserves_reference_on_database_failure(self):
        ref_id = self._seed_and_get_martin_id()
        db.session.execute(text("""
            CREATE TRIGGER prevent_book_reference_delete
            BEFORE DELETE ON reference_items
            BEGIN
                SELECT RAISE(ABORT, 'delete not allowed');
            END
        """))
        db.session.commit()

        try:
            response = self.client.post(
                f"/references/book/{ref_id}/delete",
                follow_redirects=True,
            )

            self.assertEqual(response.status_code, 500)
            self.assertIn(
                b"Could not delete the reference. Please try again.",
                response.data,
            )
            self.assertIn(b"Martin08", response.data)
            row = db.session.execute(
                text("SELECT * FROM reference_items WHERE id = :id"),
                {"id": ref_id},
            ).first()
            self.assertIsNotNone(row)
        finally:
            db.session.rollback()
            db.session.execute(text("DROP TRIGGER prevent_book_reference_delete"))
            db.session.commit()


class TestFolderRoutes(IndexRouteTestCase):
    def test_create_folder_with_name_redirects_and_displays_empty_folder(self):
        response = self.client.post(
            "/folders",
            data={"folder_name": "Thesis"},
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Thesis", response.data)
        self.assertIn(b"0 references", response.data)

    def test_create_folder_without_name_uses_default_name(self):
        first = self.client.post("/folders", data={"folder_name": ""}, follow_redirects=True)
        second = self.client.post("/folders", data={"folder_name": "   "}, follow_redirects=True)

        self.assertEqual(first.status_code, 200)
        self.assertIn(b"Project folder", first.data)
        self.assertEqual(second.status_code, 200)
        self.assertIn(b"Project folder (2)", second.data)

    def test_create_folder_duplicate_name_appends_incrementing_suffix(self):
        create_folder("Thesis")

        second = self.client.post(
            "/folders",
            data={"folder_name": "Thesis"},
            follow_redirects=True,
        )
        third = self.client.post(
            "/folders",
            data={"folder_name": "Thesis"},
            follow_redirects=True,
        )

        self.assertEqual(second.status_code, 200)
        self.assertIn(b"Thesis (2)", second.data)
        self.assertEqual(third.status_code, 200)
        self.assertIn(b"Thesis (3)", third.data)

    def test_selecting_folder_filters_references_and_adds_to_selected_folder(self):
        seed_db()
        thesis = create_folder("Thesis")

        empty_view = self.client.get(f"/?folder={thesis['id']}")
        self.assertEqual(empty_view.status_code, 200)
        self.assertIn(b"0 references", empty_view.data)
        self.assertNotIn(b"Martin08", empty_view.data)

        created = self.client.post(
            "/references/new",
            data={
                "folder_id": str(thesis["id"]),
                "key": "Martin08",
                "author": "Robert C. Martin",
                "title": "Clean Code",
                "year": "2008",
                "publisher": "Prentice Hall",
            },
            follow_redirects=True,
        )
        self.assertEqual(created.status_code, 200)
        self.assertIn(b"1 reference", created.data)
        self.assertIn(b"Martin08", created.data)

    def test_rename_folder_updates_name_and_disambiguates_duplicate(self):
        thesis = create_folder("Thesis")
        create_folder("Seminar")

        ok = self.client.post(
            f"/folders/{thesis['id']}/rename",
            data={"folder_name": "Master Thesis"},
            follow_redirects=True,
        )
        self.assertEqual(ok.status_code, 200)
        self.assertIn(b"Master Thesis", ok.data)

        dup = self.client.post(
            f"/folders/{thesis['id']}/rename",
            data={"folder_name": "Seminar"},
            follow_redirects=True,
        )
        self.assertEqual(dup.status_code, 200)
        self.assertIn(b"Seminar (2)", dup.data)

        missing = self.client.post("/folders/999/rename", data={"folder_name": "Other"})
        self.assertEqual(missing.status_code, 404)

    def test_delete_folder_removes_folder_and_its_references(self):
        thesis = create_folder("Thesis")
        create_reference(
            "book",
            {
                "key": "Knuth97",
                "title": "TAOCP",
                "author": "Knuth",
                "year": 1997,
                "publisher": "AW",
            },
            thesis["id"],
        )

        response = self.client.post(
            f"/folders/{thesis['id']}/delete",
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(b"Thesis", response.data)
        self.assertNotIn(b"Knuth97", response.data)

        missing = self.client.post("/folders/999/delete")
        self.assertEqual(missing.status_code, 404)

    def test_folder_and_reference_reject_values_exceeding_max_length(self):
        long_folder = self.client.post("/folders", data={"folder_name": "F" * 101})
        self.assertEqual(long_folder.status_code, 400)

        thesis = create_folder("Thesis")
        long_rename = self.client.post(
            f"/folders/{thesis['id']}/rename",
            data={"folder_name": "R" * 101},
        )
        self.assertEqual(long_rename.status_code, 400)

        long_key = self.client.post(
            "/references/new",
            data={
                "key": "K" * 101,
                "author": "Author",
                "title": "Title",
                "year": "2024",
                "publisher": "Publisher",
            },
        )
        self.assertEqual(long_key.status_code, 400)
        self.assertIn(b"Maximum length for key is 100 characters.", long_key.data)


class TestSearchRoutes(IndexRouteTestCase):
    def _add_book(self, folder_id, key, author, title, year, pages=""):
        return create_reference(
            "book",
            {
                "key": key,
                "author": author,
                "title": title,
                "year": year,
                "publisher": "Test Publisher",
                "pages": pages,
            },
            folder_id,
        )

    def _add_article(self, folder_id, key, author, title, year, journal):
        return create_reference(
            "article",
            {
                "key": key,
                "author": author,
                "title": title,
                "year": year,
                "journal": journal,
            },
            folder_id,
        )

    def test_search_matches_multiple_words_across_fields(self):
        folder = create_folder("Thesis")

        self._add_book(
            folder["id"],
            "Lovelace1843",
            "Ada Lovelace",
            "Analytical Engine",
            1843,
        )
        self._add_book(
            folder["id"],
            "Lovelace1844",
            "Ada Lovelace",
            "Another Book",
            1844,
        )

        response = self.client.get("/?query=Ada+1843")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Lovelace1843", response.data)
        self.assertNotIn(b"Lovelace1844", response.data)

    def test_search_matches_pages_field(self):
        folder = create_folder("Thesis")

        self._add_book(
            folder["id"],
            "PagesTest",
            "Test Author",
            "Test Book",
            2020,
            pages="42-48",
        )

        response = self.client.get("/?query=42-48")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"PagesTest", response.data)

    def test_search_covers_all_folders(self):
        first_folder = create_folder("Thesis")
        second_folder = create_folder("Seminar")

        self._add_book(
            first_folder["id"],
            "ThesisBook",
            "Author A",
            "Thesis Book",
            2020,
        )
        self._add_book(
            second_folder["id"],
            "SeminarBook",
            "Author B",
            "Seminar Book",
            2021,
        )

        response = self.client.get("/?query=SeminarBook")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"SeminarBook", response.data)
        self.assertNotIn(b"ThesisBook", response.data)
        self.assertIn(b"Seminar", response.data)

    def test_filter_by_reference_type_without_text_query(self):
        folder = create_folder("Thesis")

        self._add_book(
            folder["id"],
            "BookTest",
            "Test Author",
            "Test Book",
            2020,
        )
        self._add_article(
            folder["id"],
            "ArticleTest",
            "Test Author",
            "Test Article",
            2021,
            "Test Journal",
        )

        response = self.client.get("/?ref_type=article")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"ArticleTest", response.data)
        self.assertNotIn(b"BookTest", response.data)
        self.assertIn(b"All folders", response.data)

    def test_search_and_reference_type_filter_work_together(self):
        folder = create_folder("Thesis")

        self._add_book(
            folder["id"],
            "BookSmith",
            "John Smith",
            "Test Book",
            2020,
        )
        self._add_article(
            folder["id"],
            "ArticleSmith",
            "John Smith",
            "Test Article",
            2020,
            "Test Journal",
        )

        response = self.client.get("/?query=Smith&ref_type=article")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"ArticleSmith", response.data)
        self.assertNotIn(b"BookSmith", response.data)

    def test_search_with_no_matches_shows_empty_message(self):
        response = self.client.get("/?query=NoSuchReference123")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            b"No references match the current search and filters.",
            response.data,
        )
        
    def test_invalid_reference_type_defaults_to_all(self):
        folder = create_folder("Thesis")

        self._add_book(
            folder["id"],
            "BookTest",
            "Test Author",
            "Test Book",
            2020,
        )
        self._add_article(
            folder["id"],
            "ArticleTest",
            "Test Author",
            "Test Article",
            2021,
            "Test Journal",
        )

        response = self.client.get("/?ref_type=invalid")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"BookTest", response.data)
        self.assertIn(b"ArticleTest", response.data)

    def test_move_references_json_moves_and_disambiguates(self):
        source = create_folder("Source")
        target = create_folder("Target")
        ref_a = self._add_book(source["id"], "SharedKey", "Author A", "Book A", 2020)
        ref_b = self._add_book(source["id"], "UniqueKey", "Author B", "Book B", 2021)
        self._add_book(target["id"], "SharedKey", "Existing", "Existing Book", 2019)

        response = self.client.post(
            "/references/move",
            json={"reference_ids": [ref_a, ref_b], "target_folder_id": target["id"]},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"moved": 2, "target_folder_id": target["id"]},
        )
        target_page = self.client.get(f"/?folder={target['id']}")
        self.assertIn(b"SharedKey_2", target_page.data)
        self.assertIn(b"UniqueKey", target_page.data)
        source_page = self.client.get(f"/?folder={source['id']}")
        self.assertIn(b"0 references", source_page.data)

    def test_move_references_returns_400_for_invalid_payload(self):
        folder = create_folder("Target")

        res_empty = self.client.post(
            "/references/move",
            json={"reference_ids": [], "target_folder_id": folder["id"]},
        )
        res_bad_folder = self.client.post(
            "/references/move",
            json={"reference_ids": [1], "target_folder_id": "invalid"},
        )

        self.assertEqual(res_empty.status_code, 400)
        self.assertEqual(res_bad_folder.status_code, 400)

    def test_move_references_returns_404_for_missing_folder_or_refs(self):
        folder = create_folder("Target")
        ref_id = self._add_book(folder["id"], "Ref1", "Author", "Book", 2022)

        res_missing_folder = self.client.post(
            "/references/move",
            json={"reference_ids": [ref_id], "target_folder_id": 99999},
        )
        res_missing_refs = self.client.post(
            "/references/move",
            json={"reference_ids": [99999], "target_folder_id": folder["id"]},
        )

        self.assertEqual(res_missing_folder.status_code, 404)
        self.assertEqual(res_missing_refs.status_code, 404)

    def test_index_renders_move_menu_attributes_on_reference_actions(self):
        folder = create_folder("Thesis")
        ref_id = self._add_book(folder["id"], "Ref1", "Author", "Book", 2022)

        response = self.client.get(f"/?folder={folder['id']}")

        self.assertEqual(response.status_code, 200)
        self.assertIn(f'data-ref-id="{ref_id}"'.encode(), response.data)
        self.assertIn(f'data-ref-folder-id="{folder["id"]}"'.encode(), response.data)

    def test_delete_references_route_deletes_selected_and_validates_input(self):
        folder = create_folder("Thesis")
        ref_a = self._add_book(folder["id"], "RefA", "Author A", "Book A", 2022)
        ref_b = self._add_book(folder["id"], "RefB", "Author B", "Book B", 2023)
        ref_c = self._add_book(folder["id"], "RefC", "Author C", "Book C", 2024)

        bad_res = self.client.post("/references/delete", json={"reference_ids": []})
        self.assertEqual(bad_res.status_code, 400)

        missing_res = self.client.post("/references/delete", json={"reference_ids": [99999]})
        self.assertEqual(missing_res.status_code, 404)

        res = self.client.post("/references/delete", json={"reference_ids": [ref_a, ref_b]})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json(), {"deleted": 2})

        remaining = self.client.get(f"/?folder={folder['id']}")
        self.assertNotIn(b"RefA", remaining.data)
        self.assertNotIn(b"RefB", remaining.data)
        self.assertIn(f'data-ref-id="{ref_c}"'.encode(), remaining.data)
