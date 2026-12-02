# Search suggestion tests (GET /api/search/suggest)
# Created by Nicco Hill 12/2/2026
#
# Every test listing title starts with a random word (self.word, e.g. "qzt4f9a1") so the
# tests only ever match their own listings, never the demo data already in the database.
#
# Run: python -m pytest backend/tests/test_search_suggest.py -v
# Needs the database from .env (local Postgres). Skips if it can't connect.

import os
import sys
import unittest
import uuid

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

for path in (PROJECT_ROOT, BACKEND_ROOT):
    if path not in sys.path:
        sys.path.append(path)

from app import create_app
from backend.config.db import get_connection
from backend.tests.fixture_helpers import DemoFixtures


class TestSearchSuggest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        conn = get_connection()
        if conn is None:
            raise unittest.SkipTest("Database not available for search tests.")
        conn.close()

        cls.app = create_app()
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()

        cls.data = DemoFixtures()
        seller = cls.data.create_user("searchseller")
        cls.store_id = cls.data.create_storefront(seller["id"])
        closed_seller = cls.data.create_user("searchclosed")
        cls.closed_store_id = cls.data.create_storefront(closed_seller["id"], is_active=False)

    @classmethod
    def tearDownClass(cls):
        cls.data.cleanup()

    def setUp(self):
        self.word = "qz" + uuid.uuid4().hex[:6]   # a word no real listing contains

    def _listing(self, title, status="ACTIVE", store_id=None):
        """Add a listing with exactly this title (the fixture helper would add a suffix)."""
        self.data._run(
            """INSERT INTO listings (storefront_id, title, price, fulfillment_type, quantity_on_hand, status)
               VALUES (%s, %s, 10, 'IN_STOCK', 1, %s)""",
            (store_id or self.store_id, title, status), fetch=False,
        )

    def _suggest(self, typed):
        response = self.client.get("/api/search/suggest", query_string={"q": typed})
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        return response.get_json()["suggestions"]

    # SS-01 - Titles containing the typed text are suggested, ignoring capitals.
    def test_matches_part_of_title_any_case(self):
        self._listing(f"{self.word} Varsity Jacket")
        self._listing(f"{self.word} Tote Bag")

        self.assertEqual(self._suggest(f"{self.word} VARSITY"), [f"{self.word} Varsity Jacket"])
        self.assertEqual(self._suggest(f"{self.word} varsity jack"), [f"{self.word} Varsity Jacket"])

    # SS-02 - At most 5 suggestions come back.
    def test_returns_at_most_five(self):
        for n in range(7):
            self._listing(f"{self.word} Hoodie {n}")
        self.assertEqual(len(self._suggest(self.word)), 5)

    # SS-03 - Titles that start with the typed text come before titles that only contain it.
    def test_titles_starting_with_text_come_first(self):
        self._listing(f"Old {self.word}")
        self._listing(f"{self.word} New")

        self.assertEqual(self._suggest(self.word), [f"{self.word} New", f"Old {self.word}"])

    # SS-04 - Only listings shoppers can see: no deleted or paused listings,
    # and nothing from a closed storefront. Sold-out listings still show.
    def test_hidden_listings_are_not_suggested(self):
        self._listing(f"{self.word} Live")
        self._listing(f"{self.word} Sold Out", status="SOLD_OUT")
        self._listing(f"{self.word} Deleted", status="DELETED")
        self._listing(f"{self.word} Paused", status="INACTIVE")
        self._listing(f"{self.word} Closed Store", store_id=self.closed_store_id)

        self.assertEqual(sorted(self._suggest(self.word)), [f"{self.word} Live", f"{self.word} Sold Out"])

    # SS-05 - The same title from two listings is only suggested once.
    def test_duplicate_titles_show_once(self):
        self._listing(f"{self.word} Cap")
        self._listing(f"{self.word} CAP")
        self.assertEqual(len(self._suggest(self.word)), 1)

    # SS-06 - An empty or blank search returns no suggestions (and doesn't touch the database).
    def test_blank_search_returns_nothing(self):
        self.assertEqual(self._suggest(""), [])
        self.assertEqual(self._suggest("   "), [])
        self.assertEqual(self.client.get("/api/search/suggest").get_json(), {"suggestions": []})

    # SS-07 - % and _ are typed as normal characters, not database wildcards.
    # Without escaping, "%" would match every listing in the shop.
    def test_wildcards_are_treated_as_text(self):
        self._listing(f"{self.word} 100% Cotton Tee")
        self._listing(f"{self.word} Plain Tee")

        self.assertEqual(self._suggest(f"{self.word} 100%"), [f"{self.word} 100% Cotton Tee"])
        self.assertEqual(self._suggest(f"{self.word} _lain"), [])

    # SS-08 - Very long searches are cut to 50 characters instead of erroring.
    def test_long_search_is_fine(self):
        self.assertEqual(self._suggest("x" * 500), [])

    # SS-09 - Anyone can get suggestions; no login needed.
    def test_no_login_needed(self):
        self._listing(f"{self.word} Public")
        fresh_client = self.app.test_client()
        response = fresh_client.get("/api/search/suggest", query_string={"q": self.word})
        self.assertEqual(response.status_code, 200)

    # SS-10 - The storefront list includes each store's live listing titles, so the
    # search bar can find a store by what it sells (used by storefront.js).
    def test_storefront_list_includes_listing_titles(self):
        self._listing(f"{self.word} Shown")
        self._listing(f"{self.word} Gone", status="DELETED")

        stores = self.client.get("/api/storefronts").get_json()
        ours = next(s for s in stores if s["id"] == self.store_id)
        titles = [t for t in ours["listing_titles"] if t.startswith(self.word)]
        self.assertEqual(titles, [f"{self.word} Shown"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
