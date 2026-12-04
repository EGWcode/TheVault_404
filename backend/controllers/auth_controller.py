# By Ryan Grimes - Updated 3/19/2026
# auth_controller.py
# Account routes: log in, sign up, forgot username, admin log in and log out, plus the shopping bag (cart) routes.
# app.py registers this with url_prefix='/auth', so every route here starts with /auth (e.g. /auth/login).
#
# Updated by Nicco Hill - 12/2/2026: same routes and same rules, reorganized so each route reads top to bottom.
#   - SQL moved out: cart work is in services/cart_service.py, user lookups are in AuthService.
#   - Email sending moved to utils/email_sender.py.
#   - Normal and admin log in share _start_session(), so they can't drift apart.
#   - Removing a bag item now matches the listing id instead of its name.

import time

from flask import Blueprint, request, session, redirect, url_for, render_template, flash, jsonify

from config.db import get_connection
from services.auth_services import AuthService
from services.cart_service import CartError, add_item, remove_item
from utils.email_sender import email_is_configured, send_email

# Login attempt protection - Nicholas Smith 10/25/2026
# 3 wrong passwords lock the username for 60 seconds.
from services.login_security import (
    initialize_login_security,
    get_remaining_lock,
    record_failed_login,
    reset_login_attempts,
)

auth_bp = Blueprint('auth', __name__)
service = AuthService()

TRY_AGAIN_LATER = "We couldn't process your request right now. Please try again later."


def _start_session(username, role, user_id, cart):
    """Log the user in: start a fresh session cookie with who they are.

    session.clear() first, so nothing from before the login (or from another account) is kept.
    last_activity starts the 5-minute idle timer (Nicholas Smith 10/25/2026).
    user_id is what the storefront, listing and checkout pages use to check ownership (Day E 4/9/26).
    """
    session.clear()
    session['user'] = username
    session['role'] = role
    session['user_id'] = user_id
    session['cart'] = cart
    session['last_activity'] = time.time()
    session['client_idle_reset'] = True


# ---------- Log in ----------
# GET  /auth/login -> shows the log in page
# POST /auth/login -> checks the username + password; success logs the user in, failure shows a red error box
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method != 'POST':
        return render_template('login.html')

    username = request.form.get('username') or ''
    password = request.form.get('password') or ''

    conn = get_connection()
    if conn is None:
        # Errors show on the styled login page instead of a plain white page - Nicco Hill 10/20/2026
        flash("Can't reach the database right now. Please try again.", "error")
        return render_template('login.html', username=username)

    try:
        # 1. Is this username locked from too many wrong passwords?
        initialize_login_security(conn)
        seconds_left = get_remaining_lock(conn, username)
        if seconds_left > 0:
            flash(f"Too many failed attempts. Please wait {seconds_left} seconds before trying again.", "error")
            return render_template('login.html', username=username), 429

        # 2. Does the password match the hashed one in the database? role is 'user' or 'admin'.
        success, role = service.validate_login(username, password, conn)

        # 3a. Right password: log them in and send them to the right home page (David Jackson 3/23/2026)
        if success:
            reset_login_attempts(conn, username)
            user_id = service.get_user_id(conn, username)
            _start_session(username, role, user_id, service.get_user_cart(conn, user_id))

            if (role or '').lower() == 'admin':
                return redirect(url_for('admin.admin_dashboard'))
            return redirect(url_for('auth.listings'))

        # 3b. Wrong password: count the failed try
        attempts_left = record_failed_login(conn, username)
    except Exception as e:
        conn.rollback()
        print(f"Login error: {e}")
        flash("Log in is temporarily unavailable. Please try again in a moment.", "error")
        return render_template('login.html', username=username), 503
    finally:
        conn.close()

    if attempts_left == 0:
        flash("Too many incorrect login attempts. Your login is locked for 60 seconds.", "error")
        return render_template('login.html', username=username), 429

    flash(f"That username and password don't match. You have {attempts_left} attempt(s) left.", "error")
    return render_template('login.html', username=username)


# ---------- Admin log in ----------
# GET  /auth/admin-login -> shows the admin log in page
# POST /auth/admin-login -> checks an admin account (users.role = 'admin'), then opens the admin dashboard
# Added by David Jackson 4/19/26. Ethan Williams 11/9/26 replaced the old hard-coded admin/admin123
# with real admin accounts and the same 3-try lockout. Make one with: python backend/create_admin.py
@auth_bp.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method != 'POST':
        return render_template('admin_login.html')

    username = (request.form.get('username') or '').strip()
    password = request.form.get('password') or ''

    conn = get_connection()
    if conn is None:
        flash("Can't reach the database right now. Please try again.", "error")
        return render_template('admin_login.html', username=username), 503

    try:
        initialize_login_security(conn)
        seconds_left = get_remaining_lock(conn, username)
        if seconds_left > 0:
            flash(f"Too many failed attempts. Please wait {seconds_left} seconds before trying again.", "error")
            return render_template('admin_login.html', username=username), 429

        success, role = service.validate_login(username, password, conn)
        if success and (role or '').lower() == 'admin':
            reset_login_attempts(conn, username)
            _start_session(username, 'admin', service.get_user_id(conn, username), [])
            return redirect(url_for('admin.admin_dashboard'))

        # Wrong password, unknown user, or a normal account all get the same message,
        # so the page doesn't reveal which usernames exist or which accounts are admins.
        attempts_left = record_failed_login(conn, username)
    except Exception as e:
        conn.rollback()
        print(f"Admin login error: {e}")
        flash("Admin log in is temporarily unavailable. Please try again in a moment.", "error")
        return render_template('admin_login.html', username=username), 503
    finally:
        conn.close()

    if attempts_left == 0:
        flash("Too many incorrect login attempts. Admin log in is locked for 60 seconds.", "error")
        return render_template('admin_login.html', username=username), 429

    flash(f"That admin username and password don't match. You have {attempts_left} attempt(s) left.", "error")
    return render_template('admin_login.html', username=username)


# ---------- Sign up ----------
# GET  /auth/signup -> shows the sign up page
# POST /auth/signup -> creates the account, then sends the user to log in
# Errors show on the signup page instead of a white screen - Tykeara Hammond 10/15/2026
@auth_bp.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method != 'POST':
        return render_template('signup.html')

    username = request.form.get('username')
    password = request.form.get('password')
    email = request.form.get('email')
    # Classification and graduation date for the senior banner - Jaylen Belle 12/3/2026
    classification = request.form.get('classification') or ''
    grad_date = request.form.get('grad_date') or ''

    conn = get_connection()
    if conn is None:
        flash("Something went wrong, please try again.", "error")
        return render_template('signup.html', username=username, email=email)

    # AuthService checks the Hampton email and password rules, hashes the password and saves the user.
    # If it fails, message says why (e.g. username taken).
    try:
        success, message = service.register_user(username, password, email, conn, classification, grad_date)
    finally:
        conn.close()

    if success:
        return redirect(url_for('auth.login'))

    flash(message, "error")
    return render_template('signup.html', username=username, email=email)


# ---------- Forgot username ----------
# Created by Sidney Cerami 10/20/2026. Emails the username to the address on the account.
@auth_bp.route('/forgot-username', methods=['GET', 'POST'])
def forgot_username():
    if request.method != 'POST':
        return render_template('forgot_username.html')

    email = (request.form.get('email') or '').strip()
    if not email:
        flash("Enter the email address associated with your account.", "error")
        return render_template('forgot_username.html')

    if not email_is_configured():
        print("Forgot-username error: SMTP settings are not configured.")
        flash(TRY_AGAIN_LATER, "error")
        return render_template('forgot_username.html')

    try:
        username = service.find_username_by_email(email)
        if username:
            send_email(
                to=email,
                subject="Your username for The Pirate Cove",
                body=(
                    f"Your username for The Pirate Cove is: {username}\n\n"
                    "If you didn't request this, you can ignore this email."
                ),
            )
        # Same message whether or not the email has an account, so nobody can use
        # this page to find out who is signed up.
        flash("If an account matches that email, its username has been sent.", "success")
    except Exception as e:
        print(f"Forgot-username error: {e}")
        flash(TRY_AGAIN_LATER, "error")

    return render_template('forgot_username.html')


# ---------- Pages that need a logged-in user ----------
@auth_bp.route('/listings')
def listings():
    if 'user' not in session:
        return redirect(url_for('auth.login'))
    return render_template('storefront.html')


@auth_bp.route('/account')
def account():
    if 'user' not in session:
        return redirect(url_for('auth.login'))
    return render_template('account.html')


# Log out: erase everything in the session, then go back to the log in page
@auth_bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.login'))


# Who is logged in, for JavaScript on the pages (Day E 4/9/26)
@auth_bp.route('/api/auth/me')
def get_current_session_user():
    if 'user' not in session:
        return jsonify({"error": "Not logged in"}), 401
    try:
        user = service.get_user_summary(session['user'])
    except Exception as e:
        print(f"Error loading current user: {e}")
        return jsonify({"error": "Couldn't load your account right now."}), 500
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(user), 200


# ---------- Shopping bag (cart) ----------
# The rules and database work are in services/cart_service.py.

@auth_bp.route('/cart')
def view_cart():
    session.setdefault('cart', [])
    return render_template('cart.html')


# The bag as JSON, for checkout.js
@auth_bp.route('/cart/json')
def get_cart_json():
    return jsonify(session.get('cart', []))


# Add an item. Only the listing id, size and quantity come from the form;
# the name and price are read from the database (Nicholas Smith 11/13/2026).
@auth_bp.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    if 'user_id' not in session:
        flash("Please login to add items to your bag.", "error")
        return redirect(url_for('auth.login'))

    try:
        listing_id = int(request.form.get('item_id'))
        quantity = int(request.form.get('quantity', 1))
        if listing_id <= 0 or quantity <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid item or quantity."}), 400

    try:
        bag_line = add_item(session['user_id'], listing_id, quantity, request.form.get('size'))
    except CartError as e:
        return jsonify({"error": str(e)}), e.status
    except Exception as e:
        print(f"DB Error adding to cart: {e}")
        return jsonify({"error": "Unable to save item to cart."}), 503

    # Reassign the list so Flask notices the session changed and saves the cookie
    session['cart'] = session.get('cart', []) + [bag_line]

    flash(f"Added {bag_line['name']} to your bag!", "success")
    return redirect(url_for('auth.view_cart'))


# Remove the item at position <index> in the bag, from both the session and the database
@auth_bp.route('/remove_from_cart/<int:index>', methods=['POST'])
def remove_from_cart(index):
    bag = session.get('cart', [])
    if 'user_id' not in session or not 0 <= index < len(bag):
        return redirect(url_for('auth.view_cart'))

    removed = bag.pop(index)
    try:
        remove_item(session['user_id'], removed)
    except Exception as e:
        print(f"DB Error removing item: {e}")

    session['cart'] = bag
    flash(f"Removed {removed['name']} from bag.", "info")
    return redirect(url_for('auth.view_cart'))
