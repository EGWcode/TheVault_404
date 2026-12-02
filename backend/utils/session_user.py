# The Pirate Cove Campus Marketplace
# CSC 405 Sp 26'
# Created by Nicco Hill - 12/2/2026
#
# utils/session_user.py
# One place that answers "who is logged in?" and turns service errors into HTTP responses.
#
# Before this file, listing_controller.py, storefront_controller.py and return_controller.py
# each had their own copy of get_current_user(). Nicholas Smith's security fix (11/13/2026)
# made those copies read the login session instead of the X-User-Id header; this keeps
# his version and shares it, so a future change only has to be made once.

from flask import jsonify, session


def get_current_user():
    """Return {"id": ..., "role": ...} for the logged-in user, or None.

    Only the Flask session is trusted. Headers like X-User-Id are ignored, because anyone
    can type any value into a header, but the session cookie is signed with SECRET_KEY.
    """
    if not session.get("user"):
        return None

    try:
        user_id = int(session.get("user_id"))
    except (TypeError, ValueError):
        return None

    if user_id <= 0:
        return None

    return {"id": user_id, "role": session.get("role", "user")}


def not_logged_in():
    """The response every API route sends when nobody is logged in."""
    return jsonify({"error": "Unauthorized: please log in first."}), 401


def error_response(error):
    """Turn an exception raised by a service into a JSON error with the right status code.

    The listing and storefront services raise plain Exceptions with messages like
    "Unauthorized: you don't own this listing" or "Listing not found", so the message
    decides the status code: 403 for permission problems, 404 for missing things,
    and 400 for everything else (bad input).
    """
    message = str(error)
    lowered = message.lower()

    if "unauthorized" in lowered:
        status = 403
    elif "not found" in lowered:
        status = 404
    else:
        status = 400

    return jsonify({"error": message}), status
