import time

import config.db as db
import controllers.auth_controller as auth_controller


def set_logged_in_session(client, username="shopper", role="user", user_id=None, cart=None):
    with client.session_transaction() as session:
        session["user"] = username
        session["role"] = role
        session["last_activity"] = time.time()
        session["client_idle_reset"] = True

        if user_id is not None:
            session["user_id"] = user_id

        if cart is not None:
            session["cart"] = cart


def test_admin_login_page_loads(client):
    response = client.get("/auth/admin-login")
    assert response.status_code == 200


def test_valid_admin_login_creates_admin_session(client, monkeypatch, fake_connection):
    conn = fake_connection(fetchone_value=(101,))

    monkeypatch.setattr(auth_controller, "get_connection", lambda: conn)
    monkeypatch.setattr(auth_controller, "initialize_login_security", lambda connection: None)
    monkeypatch.setattr(auth_controller, "get_remaining_lock", lambda connection, user: 0)
    monkeypatch.setattr(
        auth_controller.service,
        "validate_login",
        lambda user, password, connection: (True, "admin")
    )
    monkeypatch.setattr(auth_controller, "reset_login_attempts", lambda connection, user: None)

    response = client.post(
        "/auth/admin-login",
        data={"username": "testadmin", "password": "correctpassword"}
    )

    assert response.status_code == 302

    with client.session_transaction() as session:
        assert session["user"] == "testadmin"
        assert session["role"] == "admin"
        assert session["user_id"] == 101
        assert "last_activity" in session
        assert session["client_idle_reset"] is True


def test_invalid_admin_password_is_rejected(client, monkeypatch, fake_connection):
    conn = fake_connection()

    monkeypatch.setattr(auth_controller, "get_connection", lambda: conn)
    monkeypatch.setattr(auth_controller, "initialize_login_security", lambda connection: None)
    monkeypatch.setattr(auth_controller, "get_remaining_lock", lambda connection, user: 0)
    monkeypatch.setattr(
        auth_controller.service,
        "validate_login",
        lambda user, password, connection: (False, None)
    )
    monkeypatch.setattr(auth_controller, "record_failed_login", lambda connection, user: 2)

    response = client.post(
        "/auth/admin-login",
        data={"username": "testadmin", "password": "wrongpassword"}
    )

    assert response.status_code == 200

    with client.session_transaction() as session:
        assert "user" not in session
        assert "role" not in session


def test_normal_user_cannot_log_in_as_admin(client, monkeypatch, fake_connection):
    conn = fake_connection()

    monkeypatch.setattr(auth_controller, "get_connection", lambda: conn)
    monkeypatch.setattr(auth_controller, "initialize_login_security", lambda connection: None)
    monkeypatch.setattr(auth_controller, "get_remaining_lock", lambda connection, user: 0)
    monkeypatch.setattr(
        auth_controller.service,
        "validate_login",
        lambda user, password, connection: (True, "user")
    )
    monkeypatch.setattr(auth_controller, "record_failed_login", lambda connection, user: 2)

    response = client.post(
        "/auth/admin-login",
        data={"username": "studentuser", "password": "correctpassword"}
    )

    assert response.status_code == 200

    with client.session_transaction() as session:
        assert session.get("role") != "admin"


def test_admin_login_returns_503_when_database_is_unavailable(client, monkeypatch):
    monkeypatch.setattr(auth_controller, "get_connection", lambda: None)

    response = client.post(
        "/auth/admin-login",
        data={"username": "testadmin", "password": "password"}
    )

    assert response.status_code == 503


def test_admin_login_lockout_returns_429(client, monkeypatch, fake_connection):
    conn = fake_connection()

    monkeypatch.setattr(auth_controller, "get_connection", lambda: conn)
    monkeypatch.setattr(auth_controller, "initialize_login_security", lambda connection: None)
    monkeypatch.setattr(auth_controller, "get_remaining_lock", lambda connection, user: 45)

    response = client.post(
        "/auth/admin-login",
        data={"username": "lockedadmin", "password": "wrongpassword"}
    )

    assert response.status_code == 429


def test_logout_clears_session(client):
    set_logged_in_session(client, "testuser", "user", user_id=50)

    response = client.get("/auth/logout")

    assert response.status_code == 302

    with client.session_transaction() as session:
        assert "user" not in session
        assert "role" not in session
        assert "user_id" not in session


def test_cart_is_created_when_session_has_no_cart(client):
    response = client.get("/auth/cart")

    assert response.status_code == 200

    with client.session_transaction() as session:
        assert session["cart"] == []


def test_cart_json_returns_session_cart(client):
    cart = [{
        "id": "12",
        "name": "Pirate Cove Shirt",
        "price": 25.0,
        "quantity": 1,
        "size": "M"
    }]

    with client.session_transaction() as session:
        session["cart"] = cart

    response = client.get("/auth/cart/json")

    assert response.status_code == 200
    assert response.get_json() == cart


def test_add_to_cart_requires_login(client):
    response = client.post(
        "/auth/add_to_cart",
        data={
            "item_id": 1,
            "item_name": "Test Shirt",
            "price": 20,
            "quantity": 1,
            "size": "M"
        }
    )

    assert response.status_code == 302
    assert "/auth/login" in response.location


def test_sold_out_listing_cannot_be_added_to_cart(
    client, monkeypatch, fake_connection
):
    conn = fake_connection(
        fetchone_value=("SOLD_OUT", 0, False, "Sold Out Hoodie", 45)
    )

    monkeypatch.setattr(db, "connect", lambda: conn)

    set_logged_in_session(
        client,
        username="shopper",
        role="user",
        user_id=10,
        cart=[]
    )

    response = client.post(
        "/auth/add_to_cart",
        data={
            "item_id": 5,
            "item_name": "Sold Out Hoodie",
            "price": 45,
            "quantity": 1,
            "size": "L"
        }
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == "This listing is not available."
    assert conn.committed is False

    with client.session_transaction() as session:
        assert session["cart"] == []


def test_available_listing_is_added_to_cart(
    client, monkeypatch, fake_connection
):
    conn = fake_connection(
        fetchone_value=("ACTIVE", 4, False, "Blue Hoodie", 40)
    )

    monkeypatch.setattr(db, "connect", lambda: conn)

    set_logged_in_session(
        client,
        username="shopper",
        role="user",
        user_id=10,
        cart=[]
    )

    response = client.post(
        "/auth/add_to_cart",
        data={
            "item_id": 8,
            "item_name": "Blue Hoodie",
            "price": 40,
            "quantity": 1,
            "size": "M"
        }
    )

    assert response.status_code == 302
    assert conn.committed is True

    with client.session_transaction() as session:
        assert len(session["cart"]) == 1
        assert session["cart"][0]["name"] == "Blue Hoodie"
        assert session["cart"][0]["size"] == "M"
        assert session["cart"][0]["price"] == 40.0
