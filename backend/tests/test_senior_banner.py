
#Senior account deactivation Banner - Jaylen Belle


import os
import sys
import time
from datetime import date, datetime, timedelta

import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for path in (PROJECT_ROOT, BACKEND_ROOT):
    if path not in sys.path:
        sys.path.append(path)

from app import create_app
from models import senior_banner as banner_model
from services import senior_banner as banner_service
from services.senior_banner import BANNER_WINDOW_DAYS, build_message, get_banner

TODAY = date(2027, 5, 1)


def grad_in(days):
    return TODAY + timedelta(days=days)


# ---------------------------------------------------------------- Part 1: the rules

def test_ban01_senior_inside_window_sees_days_left():
    banner = get_banner("senior", grad_in(12), today=TODAY)
    assert banner == {"days_left": 12, "message": "Your account will be deactivated in 12 days."}


def test_ban02_first_day_of_window_shows():
    banner = get_banner("senior", grad_in(BANNER_WINDOW_DAYS), today=TODAY)
    assert banner["days_left"] == BANNER_WINDOW_DAYS


def test_ban03_one_day_before_window_does_not_show():
    assert get_banner("senior", grad_in(BANNER_WINDOW_DAYS + 1), today=TODAY) is None


def test_ban04_far_away_grad_date_does_not_show():
    assert get_banner("senior", grad_in(400), today=TODAY) is None


def test_ban05_grad_date_today_says_today():
    banner = get_banner("senior", TODAY, today=TODAY)
    assert banner == {"days_left": 0, "message": "Your account will be deactivated today."}


def test_ban06_one_day_left_is_singular():
    assert get_banner("senior", grad_in(1), today=TODAY)["message"] == "Your account will be deactivated tomorrow, 1 day Left."


def test_ban07_grad_date_in_the_past_does_not_show():
    assert get_banner("senior", grad_in(-1), today=TODAY) is None
    assert get_banner("senior", grad_in(-200), today=TODAY) is None


@pytest.mark.parametrize("classification", ["freshman", "sophomore", "junior", "graduate", "", None])
def test_ban08_non_seniors_never_see_it(classification):
    assert get_banner(classification, grad_in(5), today=TODAY) is None


def test_ban09_senior_check_ignores_case_and_spaces():
    assert get_banner("  Senior ", grad_in(5), today=TODAY) is not None
    assert get_banner("SENIOR", grad_in(5), today=TODAY) is not None


@pytest.mark.parametrize("bad", [None, "", "not a date", "2027-13-40", 12345])
def test_ban10_missing_or_bad_grad_date_does_not_show(bad):
    assert get_banner("senior", bad, today=TODAY) is None


def test_ban11_grad_date_as_string_or_datetime_works():
    assert get_banner("senior", grad_in(3).isoformat(), today=TODAY)["days_left"] == 3
    assert get_banner("senior", datetime(2027, 5, 4, 15, 30), today=TODAY)["days_left"] == 3


def test_ban12_uses_the_countdown_function(monkeypatch):
    # The banner must use Anthony's countdown for the number, not its own math.
    monkeypatch.setattr(banner_service, "days_until_deactivation", lambda grad, today=None: 7)
    assert get_banner("senior", grad_in(25), today=TODAY)["days_left"] == 7


def test_build_message_numbers():
    assert build_message(30) == "Your account will be deactivated in 30 days."


# ---------------------------------------------------------------- Part 2: the banner on real pages

@pytest.fixture(scope="module")
def app():
    app = create_app()
    app.config["TESTING"] = True
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def log_in(client, user_id=1):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user"] = "bannertest"
        sess["role"] = "user"
        sess["last_activity"] = time.time()


def fake_user(monkeypatch, classification, grad_date):
    calls = []

    def fake_get_grad_info(user_id):
        calls.append(user_id)
        return classification, grad_date

    monkeypatch.setattr(banner_model, "get_grad_info", fake_get_grad_info)
    return calls


def test_ban13_senior_in_window_sees_banner_on_storefront(client, monkeypatch):
    fake_user(monkeypatch, "senior", date.today() + timedelta(days=10))
    log_in(client)
    html = client.get("/storefront").get_data(as_text=True)
    assert 'id="seniorBanner"' in html
    assert "Your account will be deactivated in 10 days." in html


def test_ban14_senior_outside_window_sees_no_banner(client, monkeypatch):
    fake_user(monkeypatch, "senior", date.today() + timedelta(days=90))
    log_in(client)
    assert 'id="seniorBanner"' not in client.get("/storefront").get_data(as_text=True)


def test_ban15_junior_sees_no_banner(client, monkeypatch):
    fake_user(monkeypatch, "junior", date.today() + timedelta(days=10))
    log_in(client)
    assert 'id="seniorBanner"' not in client.get("/storefront").get_data(as_text=True)


def test_ban16_logged_out_sees_no_banner_and_no_database_call(client, monkeypatch):
    calls = fake_user(monkeypatch, "senior", date.today() + timedelta(days=10))
    assert 'id="seniorBanner"' not in client.get("/storefront").get_data(as_text=True)
    assert calls == []


def test_ban17_uses_the_session_user_not_the_request(client, monkeypatch):
    calls = fake_user(monkeypatch, "senior", date.today() + timedelta(days=10))
    log_in(client, user_id=42)
    client.get("/storefront?user_id=7", headers={"X-User-Id": "7"})
    assert calls == [42]


def test_ban18_database_problem_does_not_break_the_page(client, monkeypatch):
    def broken(user_id):
        raise RuntimeError("database is down")

    monkeypatch.setattr(banner_model, "get_grad_info", broken)
    log_in(client)
    response = client.get("/storefront")
    assert response.status_code == 200
    assert 'id="seniorBanner"' not in response.get_data(as_text=True)


def test_ban19_last_week_uses_urgent_style(client, monkeypatch):
    fake_user(monkeypatch, "senior", date.today() + timedelta(days=3))
    log_in(client)
    assert "senior-banner-urgent" in client.get("/storefront").get_data(as_text=True)