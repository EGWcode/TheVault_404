import time


def set_logged_in_session(client, username, role):
    with client.session_transaction() as session:
        session["user"] = username
        session["role"] = role
        session["last_activity"] = time.time()
        session["client_idle_reset"] = True


def test_admin_dashboard_requires_login(client):
    response = client.get("/admin")
    assert response.status_code == 401


def test_normal_user_cannot_open_admin_dashboard(client):
    set_logged_in_session(client, "studentuser", "user")

    response = client.get("/admin")

    assert response.status_code == 403


def test_admin_can_open_admin_dashboard(client):
    set_logged_in_session(client, "testadmin", "admin")

    response = client.get("/admin")

    assert response.status_code == 200
