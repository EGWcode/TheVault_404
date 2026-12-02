# The Pirate Cove Campus Marketplace
# CSC 405 Sp 26'
# Created by Nicco Hill - 12/2/2026
#
# services/cart_service.py
# The shopping bag's database work, moved out of auth_controller.py so the controller only
# handles the web request. The rules are the same ones Nicholas Smith added on 11/13/2026:
# the price and name always come from the database, never from what the browser sent.
#
# The bag is saved in two places:
#   - the cart_items table, so it is still there after logging out and back in
#   - the session, so pages can show it without asking the database again

from config.db import open_db


class CartError(Exception):
    """An item can't go in the bag. status is the HTTP code to send back."""

    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


def add_item(user_id, listing_id, quantity, size):
    """Check the listing can be bought, save it to cart_items, and return the bag line.

    Raises CartError if the listing is missing, paused, sold out, or doesn't have enough stock.
    """
    with open_db() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT status, quantity_on_hand, is_made_to_order, title, price FROM listings WHERE id = %s",
            (listing_id,),
        )
        row = cur.fetchone()
        if not row:
            raise CartError("This item is no longer available.", 404)

        status, in_stock, made_to_order, title, price = row
        _check_can_buy(status, in_stock, made_to_order, title, quantity)

        cur.execute(
            """
            INSERT INTO cart_items (user_id, item_id, item_name, price, quantity, size)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (user_id, listing_id, title, price, quantity, size),
        )

    return {"id": listing_id, "name": title, "price": float(price), "quantity": quantity, "size": size}


def _check_can_buy(status, in_stock, made_to_order, title, quantity):
    """Made-to-order items have no stock limit. Everything else needs enough on hand."""
    if status != "ACTIVE":
        raise CartError("This listing is not available.", 409)
    if made_to_order or in_stock is None:
        return
    if int(in_stock) <= 0:
        raise CartError(f"{title} is sold out and cannot be added to your bag.", 409)
    if quantity > int(in_stock):
        raise CartError("Requested quantity exceeds available stock.", 409)


def remove_item(user_id, bag_line):
    """Delete one saved copy of this bag line from cart_items.

    Matches on the listing id and size. (Before 12/2/2026 it matched on the item's name,
    so two different listings with the same title could remove the wrong one.)
    """
    with open_db() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            DELETE FROM cart_items
            WHERE id = (
                SELECT id FROM cart_items
                WHERE user_id = %s AND item_id = %s AND size IS NOT DISTINCT FROM %s
                LIMIT 1
            )
            """,
            (user_id, bag_line.get("id"), bag_line.get("size")),
        )
