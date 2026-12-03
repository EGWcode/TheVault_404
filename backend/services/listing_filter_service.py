#Created by Tykeara Hammond 12/2/2026
#This file is for the filtering of listings based on category, color, size, and maximum results.

import os
import psycopg2
import psycopg2.extras

#The fixed lists everyone uses
CATEGORIES = ["shirts", "coats_jackets", "bottoms", "accessories", "other"]
DEPARTMENTS = ["mens", "womens", "unisex"]
COLORS = ["black", "white", "gray", "navy", "blue", "red", "green", "yellow", "orange", "purple", "pink", "brown", "beige", "multi"]
SIZES = ["xs", "s", "m", "l", "xl", "xxl"]
MAX_RESULTS = 100


class FilterError(ValueError):
    """A filter value that isn't allowed. The controller turns this into a 400 Bad Request response."""
    pass


#A web request that can hold several values per name
def _get_values(args, name, keep_repeats=False): 
    """All the values picked for one filter as a list"""
    if hasattr(args, "getlist"):
        raw_values = args.getlist(name)
    else:
        raw_values = args.get(name, [])
        if not isinstance(raw_values, list):
            raw_values = [raw_values]

    # Clean each pick: make lowercase, skip blanks and repeats.
    values = []
    for value in raw_values:
        cleaned_value = (value or "").strip().lower()
        if cleaned_value and (keep_repeats or cleaned_value not in values):
            values.append(cleaned_value)
    return values


# makes sure every pick is allowed
def _check_all(values, allowed, label):
    for value in values:
        if value not in allowed:
            raise FilterError("Unknown " + label + ": " + value)
    return values


# reads all the filters from the page address
def parse_filters(args):
    filters = {}

    # Category, color and department: read the picks, check them, keep them.
    categories = _check_all(_get_values(args, "category"), CATEGORIES, "category")
    if categories:
        filters["category"] = categories

    colors = _check_all(_get_values(args, "color"), COLORS, "color")
    if colors:
        filters["color"] = colors

    departments = _check_all(_get_values(args, "department"), DEPARTMENTS, "department")
    if departments:
        filters["department"] = departments

    storefronts = []
    for value in _get_values(args, "storefront"):
        if not (value.isascii() and value.isdigit() and len(value) <= 9) or int(value) < 1:
            raise FilterError("Storefront must be a positive number.")
        storefronts.append(int(value))
    if storefronts:
        filters["storefront_id"] = storefronts

    # Hampton Merch checkbox 1 means on 0 means off anything else is an error
    merch = _get_values(args, "merch", keep_repeats=True)
    for value in merch:
        if value not in ("1", "true", "yes", "on", "0", "false", "no", "off"):
            raise FilterError("merch must be 1 or 0.")
    if merch and merch[-1] in ("1", "true", "yes", "on"):
        filters["merch"] = True

    return filters


# STEP 2: WRITE THE DATABASE SEARCH (SQL)
def build_filter_query(filters):
     # The base search: listings joined with their storefront's name.
    sql = (
        "SELECT l.id, l.title, l.description, l.price, l.status, l.category, l.color, "
        "l.department, l.is_hampton_merch, l.storefront_id, s.brand_name "
        "FROM listings l JOIN storefronts s ON s.id = l.storefront_id"
    )

    # Always hide deleted and paused listings, the same rule the rest of
    # our code uses (storefront_model.py). Sold-out listings still show.
    conditions = ["l.status NOT IN ('DELETED', 'INACTIVE')"]
    params = []

    # Add one condition per picked filter.
    for key, column in (("category", "l.category"), ("color", "l.color"),
                        ("department", "l.department"), ("storefront_id", "l.storefront_id")):
        if key in filters:
            conditions.append(column + " = ANY(%s)")
            params.append(list(filters[key]))
    if filters.get("merch"):
        conditions.append("l.is_hampton_merch = TRUE")

    sql += " WHERE " + " AND ".join(conditions)

    # Newest listings first, at most 100.
    sql += " ORDER BY l.id DESC LIMIT %s"
    params.append(MAX_RESULTS)
    return sql, params


# CONNECT TO THE DB
def get_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        port=int(os.getenv("DB_PORT", 5432)),
    )


# RUN THE SEARCH AND RETURN THE LISTINGS
def get_filtered_listings(filters):
    sql, params = build_filter_query(filters)

    # Open the connection, run the search, and always close the connection
    # afterwards (the "finally" part runs even if something goes wrong).
    conn = get_connection()
    try:
        # RealDictCursor gives each row as {"title": ..., "price": ...}
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
    finally:
        conn.close()

    # The database gives prices as a Decimal type; turn them into normal
    # numbers so they can be sent back as JSON.
    for row in rows:
        row["price"] = float(row["price"])
    return rows
