# The Pirate Cove Campus Marketplace
# CSC 405 Sp 26'
# Created by Nicco Hill - 12/2/2026
#
# services/listing_form.py
# Reads and checks the Create Listing form (POST /api/listings/create).
#
# These checks used to sit inside create_listing_from_form() in listing_controller.py,
# which made it a 177-line function. They are the same rules (written 11/12/2026),
# just split into one small function per field so each rule is easy to find and explain.
#
# Every check runs BEFORE any image is uploaded, so a bad form never leaves
# orphaned image files in S3.

import json
from decimal import Decimal, InvalidOperation

MAX_TITLE_LENGTH = 120                    # listings.title is VARCHAR(120)
MAX_PRICE = Decimal("99999999.99")        # listings.price is NUMERIC(10,2)
MAX_IMAGES = 4
ALLOWED_SIZES = ("XS", "S", "M", "L", "XL", "XXL", "One Size")
ALLOWED_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp")


class ListingFormError(ValueError):
    """Something in the form is wrong. The message is shown to the seller as-is."""


def read_listing_form(form, files):
    """Check the whole form and return (listing_data, size_quantities, image_files).

    Raises ListingFormError with a friendly message at the first problem found.
    """
    title = _read_title(form)
    price = _read_price(form)
    fulfillment_type = _read_choice(form, "fulfillment_type", "IN_STOCK", ("IN_STOCK", "PREORDER"))
    status = _read_choice(form, "status", "ACTIVE", ("ACTIVE", "INACTIVE"), uppercase=True)
    sizes = _read_sizes(form)
    size_quantities = _read_size_quantities(form, sizes)
    quantity_on_hand = _total_quantity(form, size_quantities)
    image_files = _read_images(files)

    listing_data = {
        "title": title,
        "price": price,
        "fulfillment_type": fulfillment_type,
        "status": status,
        "description": "",
        "sizes_available": sizes,
        "quantity_on_hand": quantity_on_hand,
        "is_made_to_order": form.get("is_made_to_order", "false").lower() in ("true", "1", "yes"),
    }
    return listing_data, size_quantities, image_files


def stock_for_size(size, size_quantities, quantity_on_hand):
    """How many of one size to stock: its own quantity if the seller gave one, otherwise the total."""
    return size_quantities.get(size, quantity_on_hand)


# ---------- One function per field ----------

def _read_title(form):
    title = form.get("title", "").strip()
    if not title:
        raise ListingFormError("title is required.")
    if len(title) > MAX_TITLE_LENGTH:
        raise ListingFormError(f"title must be {MAX_TITLE_LENGTH} characters or fewer.")
    return title


def _read_price(form):
    raw = form.get("price", "").strip()
    if not raw:
        raise ListingFormError("price is required.")

    try:
        price = Decimal(raw)
    except InvalidOperation:
        raise ListingFormError("price must be a number.")

    if not price.is_finite():  # Decimal accepts "nan" and "inf", so reject them here
        raise ListingFormError("price must be a number.")
    if price < 0:
        raise ListingFormError("price cannot be negative.")
    if price > MAX_PRICE:
        raise ListingFormError(f"price cannot be more than ${MAX_PRICE:,}.")
    if price != price.quantize(Decimal("0.01")):
        raise ListingFormError("price can have at most 2 decimal places.")

    return float(price)


def _read_choice(form, field, default, allowed, uppercase=False):
    value = form.get(field, default).strip()
    if uppercase:
        value = value.upper()
    if value not in allowed:
        raise ListingFormError(f"{field} must be {' or '.join(allowed)}.")
    return value


def _read_sizes(form):
    """sizes_available arrives as a JSON list, e.g. '["S", "M"]'."""
    try:
        sizes = json.loads(form.get("sizes_available", "[]"))
    except json.JSONDecodeError:
        raise ListingFormError("Invalid sizes_available format.")

    if not isinstance(sizes, list) or not sizes:
        raise ListingFormError("At least one size must be selected.")
    if any(size not in ALLOWED_SIZES for size in sizes):
        raise ListingFormError(f"Sizes must be from: {', '.join(ALLOWED_SIZES)}.")
    if len(set(sizes)) != len(sizes):
        raise ListingFormError("Each size can only be listed once.")
    return sizes


def _read_size_quantities(form, sizes):
    """size_quantities arrives as a JSON object, e.g. '{"S": 2, "M": 3}'. It's optional."""
    raw = form.get("size_quantities", "{}")
    try:
        quantities = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        raise ListingFormError("Invalid size_quantities format.")
    if not isinstance(quantities, dict):
        raise ListingFormError("Invalid size_quantities format.")

    cleaned = {}
    for size, given in quantities.items():
        if size not in sizes:
            raise ListingFormError(f"Quantity given for size '{size}', which wasn't selected.")

        not_whole = ListingFormError(f"Quantity for size {size} must be a whole number.")
        try:
            qty = int(given)
        except (TypeError, ValueError):
            raise not_whole
        if isinstance(given, float) and given != qty:  # int(1.5) would quietly give 1
            raise not_whole
        if qty < 0:
            raise ListingFormError(f"Quantity for size {size} cannot be negative.")

        cleaned[size] = qty
    return cleaned


def _total_quantity(form, size_quantities):
    """The listing's total stock: the sum of the sizes if given, else the quantity_on_hand field."""
    if size_quantities:
        return sum(size_quantities.values())

    total = form.get("quantity_on_hand", type=int)
    if total is None:
        return 0
    if total < 0:
        raise ListingFormError("quantity_on_hand cannot be negative.")
    return total


def _read_images(files):
    """1 to 4 image files. The first one becomes the listing's main picture."""
    images = [f for f in files.getlist("listing_images") if f and f.filename]

    # Older pages send a single file named listing_image instead
    single = files.get("listing_image")
    if not images and single and single.filename:
        images = [single]

    if not images:
        raise ListingFormError("At least one listing image is required.")
    if len(images) > MAX_IMAGES:
        raise ListingFormError(f"You can upload up to {MAX_IMAGES} listing images.")
    if any(not f.filename.lower().endswith(ALLOWED_IMAGE_EXTENSIONS) for f in images):
        raise ListingFormError("Image must be PNG, JPG, JPEG, GIF, or WebP.")
    return images
