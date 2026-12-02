# Browse page tests (Noah Green's screens): Brands, Categories, New Drops and Hot!
# Created by Nicco Hill 12/2/2026
# Covers the server side: the four pages load, and GET /api/discover/listings
# (Noah Green 10/17/2026) checks its input and returns the right listings in the right order.
# The JavaScript on these pages is tested in test_js/browse_pages.test.js.
#
# Run: python -m pytest backend/tests/test_browse_pages.py -v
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


class TestBrowsePages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        conn = get_connection()
        if conn is None:
            raise unittest.SkipTest("Database not available for browse page tests.")
        conn.close()

        cls.app = create_app()
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()

        cls.data = DemoFixtures()
        cls.seller = cls.data.create_user("browseseller")
        cls.buyer = cls.data.create_user("browsebuyer")
        cls.store_id = cls.data.create_storefront(cls.seller["id"])
        closed_owner = cls.data.create_user("browseclosed")
        cls.closed_store_id = cls.data.create_storefront(closed_owner["id"], is_active=False)

    @classmethod
    def tearDownClass(cls):
        cls.data.cleanup()  # deleting the users removes their stores, listings and orders

    def _listings(self, sort, limit=48):
        response = self.client.get("/api/discover/listings", query_string={"sort": sort, "limit": limit})
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        return response.get_json()

    def _order(self, listing_id, quantity, status="SUBMITTED"):
        """Record an order for `quantity` of a listing, the way checkout would."""
        order = self.data._run(
            """INSERT INTO orders (user_id, confirmation_number, buyer_first_name, buyer_last_name,
                                   buyer_email, buyer_contact, buyer_meeting_location, total_amount, order_status)
               VALUES (%s, %s, 'Test', 'Buyer', 't@my.hamptonu.edu', '7575550100', 'Library', 10, %s)
               RETURNING id""",
            (self.buyer["id"], "TEST-" + uuid.uuid4().hex[:12], status),
        )
        self.data._run(
            """INSERT INTO order_items (order_id, listing_id, item_name, quantity, price_at_purchase)
               VALUES (%s, %s, 'Test', %s, 10)""",
            (order[0], listing_id, quantity), fetch=False,
        )

    # BR-01 - All four browse pages load and tell discover.js which page they are.
    def test_pages_load(self):
        pages = {"/brands": "brands", "/categories": "categories", "/new-drops": "new", "/hot": "hot"}
        for url, page in pages.items():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                html = response.get_data(as_text=True)
                self.assertIn(f'data-page="{page}"', html)
                self.assertIn('id="results"', html)
                self.assertIn("js/discover.js", html)

    # BR-02 - Only the Brands and Categories pages have the storefront search box.
    def test_search_box_only_on_storefront_pages(self):
        for url, has_search in {"/brands": True, "/categories": True, "/new-drops": False, "/hot": False}.items():
            with self.subTest(url=url):
                html = self.client.get(url).get_data(as_text=True)
                self.assertEqual('id="browseSearch"' in html, has_search)

    # BR-03 - The listings API refuses a bad sort or limit with a clear message.
    def test_api_checks_its_input(self):
        bad_sort = self.client.get("/api/discover/listings?sort=cheapest")
        self.assertEqual(bad_sort.status_code, 400)
        self.assertIn("sort must be new or hot", bad_sort.get_json()["error"])

        bad_limit = self.client.get("/api/discover/listings?limit=lots")
        self.assertEqual(bad_limit.status_code, 400)
        self.assertIn("limit must be a number", bad_limit.get_json()["error"])

    # BR-04 - limit is kept between 1 and 48.
    def test_limit_is_capped(self):
        self.data.create_listing(self.store_id, title="Cap Check A")
        self.data.create_listing(self.store_id, title="Cap Check B")
        self.assertEqual(len(self._listings("new", limit=1)), 1)
        self.assertLessEqual(len(self._listings("new", limit=1000)), 48)
        self.assertEqual(len(self._listings("new", limit=-5)), 1)  # below 1 becomes 1

    # BR-05 - New Drops shows the newest listings first, with what the card needs.
    def test_new_drops_newest_first(self):
        older = self.data.create_listing(self.store_id, title="Older Drop")
        newer = self.data.create_listing(self.store_id, title="Newer Drop", price=12.5)

        listings = self._listings("new")
        ids = [item["id"] for item in listings]
        self.assertLess(ids.index(newer), ids.index(older))

        card = listings[ids.index(newer)]
        for field in ("title", "price", "status", "brand_name", "storefront_id", "image_url", "units_ordered"):
            self.assertIn(field, card)
        self.assertEqual(card["price"], 12.5)

    # BR-06 - Shoppers only see live listings: sold-out ones yes; deleted, paused,
    # or from a closed storefront no.
    def test_only_public_listings_shown(self):
        live = self.data.create_listing(self.store_id, title="Live One")
        sold_out = self.data.create_listing(self.store_id, title="Sold One", status="SOLD_OUT")
        deleted = self.data.create_listing(self.store_id, title="Deleted One", status="DELETED")
        paused = self.data.create_listing(self.store_id, title="Paused One", status="INACTIVE")
        closed = self.data.create_listing(self.closed_store_id, title="Closed Store One")

        ids = {item["id"] for item in self._listings("new")}
        self.assertTrue({live, sold_out} <= ids)
        self.assertFalse({deleted, paused, closed} & ids)

    # BR-07 - Hot! only shows listings that have been ordered, most units first,
    # and cancelled orders don't count.
    def test_hot_ranks_by_units_ordered(self):
        best = self.data.create_listing(self.store_id, title="Best Seller")
        second = self.data.create_listing(self.store_id, title="Second Seller")
        never = self.data.create_listing(self.store_id, title="Never Ordered")
        cancelled = self.data.create_listing(self.store_id, title="Only Cancelled")
        self._order(best, 900)
        self._order(best, 100)
        self._order(second, 500)
        self._order(cancelled, 5000, status="CANCELLED")

        hot = self._listings("hot")
        ids = [item["id"] for item in hot]
        self.assertLess(ids.index(best), ids.index(second))
        self.assertEqual(hot[ids.index(best)]["units_ordered"], 1000)
        self.assertNotIn(never, ids)
        self.assertNotIn(cancelled, ids)


if __name__ == "__main__":
    unittest.main(verbosity=2)
