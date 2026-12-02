# Shopping bag (cart) tests
# Created by Nicco Hill 12/2/2026, when the cart's database work moved to services/cart_service.py.
# Covers POST /auth/add_to_cart and POST /auth/remove_from_cart/<index>.
#
# Run: python -m pytest backend/tests/test_cart.py -v
# Needs the database from .env (local Postgres). Skips if it can't connect.

import os
import sys
import unittest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

for path in (PROJECT_ROOT, BACKEND_ROOT):
    if path not in sys.path:
        sys.path.append(path)

from app import create_app
from backend.config.db import get_connection
from backend.tests.fixture_helpers import DemoFixtures, log_in, log_out


class TestCart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        conn = get_connection()
        if conn is None:
            raise unittest.SkipTest("Database not available for cart tests.")
        conn.close()

        cls.app = create_app()
        cls.app.config["TESTING"] = True

        cls.data = DemoFixtures()
        cls.seller = cls.data.create_user("cartseller")
        cls.buyer = cls.data.create_user("cartbuyer")
        cls.storefront_id = cls.data.create_storefront(cls.seller["id"])

    @classmethod
    def tearDownClass(cls):
        cls.data.cleanup()  # deleting the users also deletes their cart_items rows

    def setUp(self):
        self.client = self.app.test_client()
        log_in(self.client, self.buyer)
        self.data._run("DELETE FROM cart_items WHERE user_id = %s", (self.buyer["id"],), fetch=False)

    def _add(self, listing_id, quantity=1, size="M", **extra):
        form = {"item_id": str(listing_id), "quantity": str(quantity), "size": size, **extra}
        return self.client.post("/auth/add_to_cart", data=form)

    def _saved_rows(self):
        """The buyer's cart_items rows as (listing id, price, size)."""
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT item_id, price, size FROM cart_items WHERE user_id = %s ORDER BY id",
                (self.buyer["id"],),
            )
            return cur.fetchall()
        finally:
            conn.close()

    def _session_bag(self):
        with self.client.session_transaction() as sess:
            return list(sess.get("cart", []))

    # CART-01 - Adding an item saves it to the database and the session, then shows the bag.
    def test_add_item(self):
        listing_id = self.data.create_listing(self.storefront_id, title="Cart Tee", price=25.00)

        response = self._add(listing_id)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/auth/cart"))
        self.assertEqual([(r[0], r[2]) for r in self._saved_rows()], [(listing_id, "M")])
        bag = self._session_bag()
        self.assertEqual(len(bag), 1)
        self.assertEqual(bag[0]["id"], listing_id)

    # CART-02 - Security: the price comes from the database, not from the form.
    def test_price_comes_from_database(self):
        listing_id = self.data.create_listing(self.storefront_id, title="Real Price", price=40.00)

        self._add(listing_id, price="0.01", item_name="Free stuff")

        self.assertEqual(float(self._saved_rows()[0][1]), 40.00)
        self.assertEqual(self._session_bag()[0]["price"], 40.00)
        self.assertNotEqual(self._session_bag()[0]["name"], "Free stuff")

    # CART-03 - Sold-out, paused, missing listings and too-large quantities are refused.
    def test_unavailable_items_are_refused(self):
        sold_out = self.data.create_listing(self.storefront_id, title="Gone", quantity=0)
        paused = self.data.create_listing(self.storefront_id, title="Paused", status="INACTIVE")
        two_left = self.data.create_listing(self.storefront_id, title="Two Left", quantity=2)

        cases = [
            (self._add(sold_out), 409, "sold out"),
            (self._add(paused), 409, "not available"),
            (self._add(999999999), 404, "no longer available"),
            (self._add(two_left, quantity=3), 409, "exceeds available stock"),
            (self._add("abc"), 400, "Invalid item"),
            (self._add(two_left, quantity=0), 400, "Invalid item"),
        ]
        for response, status, message in cases:
            with self.subTest(message=message):
                self.assertEqual(response.status_code, status, response.get_data(as_text=True))
                self.assertIn(message, response.get_json()["error"])
        self.assertEqual(self._saved_rows(), [])

    # CART-04 - Made-to-order items can be added even with 0 stock.
    def test_made_to_order_has_no_stock_limit(self):
        listing_id = self.data.create_listing(self.storefront_id, title="Custom", quantity=0, made_to_order=True)
        self.assertEqual(self._add(listing_id, quantity=3).status_code, 302)

    # CART-05 - Removing removes that exact listing, even when another listing has the same title.
    def test_remove_matches_listing_not_title(self):
        first = self.data.create_listing(self.storefront_id, title="Same Name")
        second = self.data.create_listing(self.storefront_id, title="Same Name")
        self._add(first)
        self._add(second)

        response = self.client.post("/auth/remove_from_cart/1")  # the second one added

        self.assertEqual(response.status_code, 302)
        self.assertEqual([r[0] for r in self._saved_rows()], [first])
        self.assertEqual([line["id"] for line in self._session_bag()], [first])

    # CART-06 - You must be logged in to add to the bag.
    def test_add_requires_login(self):
        log_out(self.client)
        listing_id = self.data.create_listing(self.storefront_id, title="Login First")

        response = self._add(listing_id)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/auth/login", response.headers["Location"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
