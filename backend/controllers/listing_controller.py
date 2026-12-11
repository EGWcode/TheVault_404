# The Pirate Cove Campus Marketplace
# CSC 405 Sp 26'
# Created by Day Ekoi - Iteration 3
# Dates: 2/25-2/26
# Updated by Day Ekoi - Iteration 5 4/10/26 - S3 image upload integration
# Updated by Nicco Hill - 12/2/2026 - shorter routes: login check and error handling are now
#   shared (utils/session_user.py), and the Create Listing form checks moved to services/listing_form.py.
#   Image and size changes now require a login (before, they crashed with a 400 instead of a 401).

"""
controllers/listing_controller.py

HTTP endpoints for listings, their images and their sizes.

Every route follows the same three steps:
  1. Find out who is logged in (get_current_user). Public routes skip this.
  2. Call one service function. The service checks ownership and the rules.
  3. Send back JSON. If the service raised an error, error_response() picks the status code.
"""

from flask import Blueprint, request, jsonify

from services.listing_form import ListingFormError, read_listing_form, stock_for_size
from services.listing_service import (
    create_listing_service,
    get_filtered_listings_service,
    get_listing_by_id_service,
    get_listings_for_storefront_service,
    get_listings_for_storefront_with_options_service,
    update_listing_service,
    delete_listing_service,
    deactivate_listing_service,
    reactivate_listing_service,
    restore_deleted_listing_service,
    add_listing_image_service,
    get_listing_images_service,
    set_primary_image_service,
    delete_listing_image_service,
    upsert_listing_size_service,
    get_listing_sizes_service,
    delete_listing_size_service,
)
from services.storefront_service import get_my_storefront_service
from utils.session_user import get_current_user, not_logged_in, error_response

listing_bp = Blueprint("listing_bp", __name__, url_prefix="/api")


# ---------- Create a listing from the Create Listing page ----------
# POST /api/listings/create   (multipart form with images)

@listing_bp.post("/listings/create")
def create_listing_from_form():
    user = get_current_user()
    if user is None:
        return not_logged_in()

    try:
        storefront = get_my_storefront_service(user)
        if storefront is None:
            return jsonify({"error": "You must create a storefront before creating listings."}), 400

        # 1. Check the whole form first, so a mistake never leaves uploaded files behind
        try:
            listing_data, size_quantities, image_files = read_listing_form(request.form, request.files)
        except ListingFormError as problem:
            return jsonify({"error": str(problem)}), 400

        # 2. Upload the pictures (to S3, or static/uploads on a local computer)
        image_urls, upload_error = _upload_listing_images(image_files)
        if upload_error:
            return jsonify({"error": upload_error}), 500

        # 3. Save the listing, then attach its pictures and per-size stock
        listing = create_listing_service(user, storefront["id"], listing_data)
        _attach_images(user, listing["id"], image_urls)
        _attach_sizes(user, listing["id"], listing_data, size_quantities)

        return jsonify(listing), 201
    except Exception as e:
        return error_response(e)


def _upload_listing_images(image_files):
    """Upload each file. Returns (urls, None) on success or ([], error message) on failure."""
    from utils.s3 import upload_image_to_s3

    urls = []
    try:
        for file in image_files:
            url = upload_image_to_s3(file, folder="listings")
            if not url:
                return [], "Failed to upload image to S3."
            urls.append(url)
    except Exception as e:
        return [], f"Error uploading image(s) to S3: {e}"
    return urls, None


def _attach_images(user, listing_id, image_urls):
    """Save the uploaded pictures on the listing. The first one is the main picture."""
    for position, url in enumerate(image_urls):
        try:
            add_listing_image_service(user, listing_id, url, is_primary=(position == 0))
        except Exception as e:
            # The listing itself is already saved; a missing picture can be added on the edit page.
            print(f"Warning: Failed to add image to listing: {e}")


def _attach_sizes(user, listing_id, listing_data, size_quantities):
    """Save how many of each size are in stock."""
    for size in listing_data["sizes_available"]:
        quantity = stock_for_size(size, size_quantities, listing_data["quantity_on_hand"])
        try:
            upsert_listing_size_service(user, listing_id, size, quantity)
        except Exception as e:
            print(f"Warning: Failed to add size {size} to listing: {e}")


# ---------- Listings ----------

@listing_bp.get("/listings")
def filter_listings_route():
    try:
        return jsonify(get_filtered_listings_service(
            category=request.args.get("category"),
            storefront=request.args.get("storefront"),
        )), 200
    except ValueError as problem:
        return jsonify({"error": str(problem)}), 400
    except ConnectionError:
        return jsonify({"error": "Database unavailable."}), 503
    except Exception:
        return jsonify({"error": "Unable to load listings."}), 500


# POST /api/storefronts/<storefront_id>/listings  (create from JSON; owner or admin)
@listing_bp.post("/storefronts/<int:storefront_id>/listings")
def create_listing_route(storefront_id):
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        data = request.get_json(silent=True) or {}
        return jsonify(create_listing_service(user, storefront_id, data)), 201
    except Exception as e:
        return error_response(e)


# GET /api/storefronts/<storefront_id>/listings  (public)
@listing_bp.get("/storefronts/<int:storefront_id>/listings")
def get_storefront_listings_route(storefront_id):
    try:
        return jsonify(get_listings_for_storefront_service(storefront_id)), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# GET /api/listings/my?include_deleted=1  (the seller's own listings, for My Storefront)
@listing_bp.get("/listings/my")
def get_my_listings_route():
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        storefront = get_my_storefront_service(user)
        if storefront is None:
            return jsonify([]), 200

        include_deleted = request.args.get("include_deleted", "0").lower() in {"1", "true", "yes"}
        listings = get_listings_for_storefront_with_options_service(storefront["id"], include_deleted=include_deleted)
        return jsonify(listings), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# GET /api/listings/<listing_id>  (public)
@listing_bp.get("/listings/<int:listing_id>")
def get_listing_route(listing_id):
    try:
        return jsonify(get_listing_by_id_service(listing_id)), 200
    except Exception as e:
        return error_response(e)


# PUT /api/listings/<listing_id>  (owner or admin)
@listing_bp.put("/listings/<int:listing_id>")
def update_listing_route(listing_id):
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        data = request.get_json(silent=True) or {}
        return jsonify(update_listing_service(user, listing_id, data)), 200
    except Exception as e:
        return error_response(e)


# DELETE /api/listings/<listing_id>  (soft delete; it can be restored later)
@listing_bp.delete("/listings/<int:listing_id>")
def delete_listing_route(listing_id):
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        return jsonify(delete_listing_service(user, listing_id)), 200
    except Exception as e:
        return error_response(e)


# PATCH /api/listings/<listing_id>/deactivate   (Day E - April 22nd)
@listing_bp.patch("/listings/<int:listing_id>/deactivate")
def deactivate_listing_route(listing_id):
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        return jsonify(deactivate_listing_service(user, listing_id)), 200
    except Exception as e:
        return error_response(e)


# PATCH /api/listings/<listing_id>/reactivate   (Day E - April 22nd)
@listing_bp.patch("/listings/<int:listing_id>/reactivate")
def reactivate_listing_route(listing_id):
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        return jsonify(reactivate_listing_service(user, listing_id)), 200
    except Exception as e:
        return error_response(e)


# PATCH /api/listings/<listing_id>/restore   (undo a delete; Day E - April 22nd)
@listing_bp.patch("/listings/<int:listing_id>/restore")
def restore_deleted_listing_route(listing_id):
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        return jsonify(restore_deleted_listing_service(user, listing_id)), 200
    except Exception as e:
        return error_response(e)


# ---------- Listing images ----------

# POST /api/listings/<listing_id>/images   body: {"image_url": ..., "is_primary": true/false}
@listing_bp.post("/listings/<int:listing_id>/images")
def add_image_route(listing_id):
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        data = request.get_json(silent=True) or {}
        result = add_listing_image_service(user, listing_id, data.get("image_url"), data.get("is_primary", False))
        return jsonify(result), 201
    except Exception as e:
        return error_response(e)


# GET /api/listings/<listing_id>/images  (public)
@listing_bp.get("/listings/<int:listing_id>/images")
def get_images_route(listing_id):
    try:
        return jsonify(get_listing_images_service(listing_id)), 200
    except Exception as e:
        return error_response(e)


# PATCH /api/listings/<listing_id>/images/<image_id>/primary
@listing_bp.patch("/listings/<int:listing_id>/images/<int:image_id>/primary")
def set_primary_route(listing_id, image_id):
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        return jsonify(set_primary_image_service(user, listing_id, image_id)), 200
    except Exception as e:
        return error_response(e)


# DELETE /api/listings/<listing_id>/images/<image_id>
@listing_bp.delete("/listings/<int:listing_id>/images/<int:image_id>")
def delete_image_route(listing_id, image_id):
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        return jsonify(delete_listing_image_service(user, listing_id, image_id)), 200
    except Exception as e:
        return error_response(e)


# ---------- Listing sizes (stock per size) ----------

# POST /api/listings/<listing_id>/sizes   body: {"size": "M", "quantity": 3}
@listing_bp.post("/listings/<int:listing_id>/sizes")
def upsert_size_route(listing_id):
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        data = request.get_json(silent=True) or {}
        return jsonify(upsert_listing_size_service(user, listing_id, data.get("size"), data.get("quantity"))), 200
    except Exception as e:
        return error_response(e)


# GET /api/listings/<listing_id>/sizes  (public)
@listing_bp.get("/listings/<int:listing_id>/sizes")
def get_sizes_route(listing_id):
    try:
        return jsonify(get_listing_sizes_service(listing_id)), 200
    except Exception as e:
        return error_response(e)


# DELETE /api/listings/<listing_id>/sizes/<size>
@listing_bp.delete("/listings/<int:listing_id>/sizes/<string:size>")
def delete_size_route(listing_id, size):
    user = get_current_user()
    if user is None:
        return not_logged_in()
    try:
        return jsonify(delete_listing_size_service(user, listing_id, size)), 200
    except Exception as e:
        return error_response(e)
