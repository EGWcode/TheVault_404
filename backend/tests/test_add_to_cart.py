# Tests for /auth/add_to_cart - Ethan Williams 12/2/26
# The price and name must come from the listing in the database, not from the form.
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


class TestAddToCart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config["TESTING"] = True
        conn = get_connection()
        if conn is None:
            raise unittest.SkipTest("No database available for add-to-cart tests.")
        cur = conn.cursor()
        try:
            cur.execute("SELECT id FROM users ORDER BY id LIMIT 1;")
            user = cur.fetchone()
            cur.execute(
                """SELECT id, title, price FROM listings
                   WHERE status = 'ACTIVE' AND (is_made_to_order OR COALESCE(quantity_on_hand, 0) > 0)
                   ORDER BY id LIMIT 1;"""
            )
            listing = cur.fetchone()
        finally:
            cur.close()
            conn.close()
        if not user or not listing:
            raise unittest.SkipTest("No seeded user or active listing for add-to-cart tests.")
        cls.user_id = user[0]
        cls.listing_id, cls.title, cls.price = listing

    def setUp(self):
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.user_id
            sess["cart"] = []

    def tearDown(self):
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute(
                "DELETE FROM cart_items WHERE user_id = %s AND item_id = %s;",
                (self.user_id, self.listing_id),
            )
            conn.commit()
        finally:
            cur.close()
            conn.close()

    def _cart(self):
        with self.client.session_transaction() as sess:
            return list(sess.get("cart", []))

    def test_price_and_name_come_from_database(self):
        response = self.client.post("/auth/add_to_cart", data={
            "item_id": self.listing_id,
            "item_name": "Fake name",
            "price": "0.01",
            "quantity": "1",
            "size": "M",
        })
        self.assertEqual(response.status_code, 302)
        cart = self._cart()
        self.assertEqual(len(cart), 1)
        self.assertEqual(cart[0]["price"], float(self.price))
        self.assertEqual(cart[0]["name"], self.title)

    def test_rejects_zero_or_negative_quantity(self):
        for qty in ("0", "-2", "abc"):
            response = self.client.post("/auth/add_to_cart", data={
                "item_id": self.listing_id, "quantity": qty, "size": "M",
            })
            self.assertEqual(response.status_code, 400, qty)
        self.assertEqual(self._cart(), [])

    def test_unknown_listing_is_rejected(self):
        response = self.client.post("/auth/add_to_cart", data={
            "item_id": 999999999, "quantity": "1", "size": "M",
        })
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self._cart(), [])

    def test_debug_session_route_is_gone(self):
        self.assertEqual(self.client.get("/auth/debug/session").status_code, 404)


if __name__ == "__main__":
    unittest.main()
