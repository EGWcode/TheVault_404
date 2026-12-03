# Created by Tykeara Hammond 12/2/2026
# This file is routes for filtering listings by category, color, department, and storefront.
from flask import Blueprint, jsonify, request

from services import listing_filter_service as filter_service

listing_filter_bp = Blueprint("listing_filter", __name__)
# ROUTE 1 GET /api/listings/filter 
@listing_filter_bp.route("/api/listings/filter", methods=["GET"])
def filter_listings():
    # Read and check the filters. A bad value -> 400 with a clear message.
    try:
        filters = filter_service.parse_filters(request.args)
    except filter_service.FilterError as err:
        return jsonify({"error": str(err)}), 400

    # Search the database. If it fails, show a friendly message and hide the
    try:
        listings = filter_service.get_filtered_listings(filters)
    except Exception:
        return jsonify({"error": "Could not load listings. Please try again."}), 500

    # Success -> 200 with the filters used, how many matched, and the listings.
    return jsonify({"filters": filters, "count": len(listings), "listings": listings}), 200
# ROUTE 2 GET /api/listings/filter/options
@listing_filter_bp.route("/api/listings/filter/options", methods=["GET"])
def filter_options():
    return jsonify({
        "categories": filter_service.CATEGORIES,
        "colors": filter_service.COLORS,
        "departments": filter_service.DEPARTMENTS,
    }), 200