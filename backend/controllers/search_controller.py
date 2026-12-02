# The Pirate Cove Campus Marketplace
# CSC 405 Sp 26'
# Created by Nicco Hill - 12/2/2026
#
# controllers/search_controller.py
# GET /api/search/suggest?q=jack -> {"suggestions": ["Jacket", "Varsity Jacket", ...]}
# Called by static/js/search_suggest.js while the user types in the header search bar.
# Public: anyone browsing can see listing titles, so no login is needed.

import logging

from flask import Blueprint, jsonify, request

from models.search_model import suggest_listing_titles

search_bp = Blueprint("search_bp", __name__, url_prefix="/api/search")

MAX_SUGGESTIONS = 5
MAX_QUERY_LENGTH = 50   # nobody types a 50+ letter search; this keeps the query cheap


@search_bp.get("/suggest")
def suggest():
    typed = (request.args.get("q") or "").strip()[:MAX_QUERY_LENGTH]
    if not typed:
        return jsonify({"suggestions": []}), 200

    try:
        return jsonify({"suggestions": suggest_listing_titles(typed, MAX_SUGGESTIONS)}), 200
    except Exception:
        logging.exception("Could not load search suggestions")
        return jsonify({"error": "Could not load suggestions."}), 503
