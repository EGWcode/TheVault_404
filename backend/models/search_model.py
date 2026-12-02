# The Pirate Cove Campus Marketplace
# CSC 405 Sp 26'
# Created by Nicco Hill - 12/2/2026
#
# models/search_model.py
# Database query behind the search bar's suggestions (GET /api/search/suggest).

from config.db import open_db


def suggest_listing_titles(typed, limit=5):
    """Up to `limit` listing titles containing what the user typed, ignoring capitals.

    - Only listings people can see in the shop: ACTIVE or SOLD_OUT, in an open storefront
      (the same rule Noah's discovery pages use).
    - Titles that START with the typed text come first ("Jack" -> "Jacket" before "Varsity Jacket").
    - The same title from two stores is only suggested once.
    """
    # % and _ are wildcards in LIKE, so escape them; then "jack" becomes "%jack%"
    safe = typed.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    contains, starts_with = f"%{safe}%", f"{safe}%"

    with open_db() as conn:
        cur = conn.cursor()
        cur.execute(
            r"""
            SELECT MIN(l.title) AS title
            FROM listings l
            JOIN storefronts s ON s.id = l.storefront_id
            WHERE s.is_active = TRUE
              AND l.status IN ('ACTIVE', 'SOLD_OUT')
              AND l.title ILIKE %s ESCAPE '\'
            GROUP BY LOWER(l.title)
            ORDER BY MIN(CASE WHEN l.title ILIKE %s ESCAPE '\' THEN 0 ELSE 1 END),
                     LOWER(l.title)
            LIMIT %s
            """,
            (contains, starts_with, limit),
        )
        return [row[0] for row in cur.fetchall()]
