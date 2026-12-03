#CREATED BY TYKEARA HAMMOND 12/2/2026
# This file is used to migrate the listings table to include category, color, department, and is_hampton_merch columns.
import os 
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from services.listing_filter_service import CATEGORIES, COLORS, DEPARTMENTS, get_connection
STEPS = [
    "ALTER TABLE listings ADD COLUMN IF NOT EXISTS category VARCHAR(30) NOT NULL DEFAULT 'other';",
    "ALTER TABLE listings ADD COLUMN IF NOT EXISTS color VARCHAR(20);",
    "ALTER TABLE listings ADD COLUMN IF NOT EXISTS department VARCHAR(10) NOT NULL DEFAULT 'unisex';",
    "ALTER TABLE listings ADD COLUMN IF NOT EXISTS is_hampton_merch BOOLEAN NOT NULL DEFAULT FALSE;",
    "CREATE INDEX IF NOT EXISTS idx_listings_category ON listings (category);",
    "CREATE INDEX IF NOT EXISTS idx_listings_color ON listings (color);",
]



# DATABASE RULES (CHECK constraints)
# The database itself refuses values that aren't on our lists, as a second
# line of defense if some other code tries to save "menswear" as a category.
def check_constraints():
    cats = ", ".join("'" + c + "'" for c in CATEGORIES)
    cols = ", ".join("'" + c + "'" for c in COLORS)
    deps = ", ".join("'" + d + "'" for d in DEPARTMENTS)
    return [
        ("listings_category_check", "CHECK (category IN (" + cats + "))"),
        ("listings_color_check", "CHECK (color IS NULL OR color IN (" + cols + "))"),
        ("listings_department_check", "CHECK (department IN (" + deps + "))"),
    ]


# RUN EVERYTHING
# "with conn" makes it one transaction: if any step fails, nothing is saved.
def migrate():
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            # Add the columns and indexes.
            for step in STEPS:
                cur.execute(step)

            # Add each rule only if it isn't already there.
            for name, rule in check_constraints():
                cur.execute("SELECT 1 FROM pg_constraint WHERE conname = %s;", (name,))
                if cur.fetchone() is None:
                    cur.execute("ALTER TABLE listings ADD CONSTRAINT " + name + " " + rule + ";")
        print("Listings now have category, color, department and is_hampton_merch.")
    finally:
        conn.close()



if __name__ == "__main__":
    migrate()