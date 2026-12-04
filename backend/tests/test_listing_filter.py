#Created by Tykeara Hammond and Claude12/3/2026
"""Tests for the listing filter feature. No real database is read or written."""

import pytest

from app import app
import services.listing_filter_service as filter_service

URL = "/api/listings/filter"
OPTIONS_URL = "/api/listings/filter/options"

# Typed out on purpose (not read from the service), so that a value that is
# accidentally removed or renamed in the service makes a test fail.
CATEGORIES = ["shirts", "coats_jackets", "bottoms", "accessories", "other"]
DEPARTMENTS = ["mens", "womens", "unisex"]
COLORS = ["black", "white", "gray", "blue", "red", "green", "yellow",
          "orange", "purple", "pink", "brown", "beige"]

HIDE_RULE = "l.status NOT IN ('DELETED', 'INACTIVE')"

FAKE_LISTING = {"id": 1, "title": "HU Hoodie", "price": 25.0, "status": "ACTIVE"}


@pytest.fixture(autouse=True)
def db_calls(monkeypatch):
    """Fake the database for every test and record the filters it was given."""
    calls = []

    def fake_get_filtered_listings(filters):
        calls.append(filters)
        return [dict(FAKE_LISTING)]

    def no_real_connection():
        raise AssertionError("A test tried to open a real database connection")

    monkeypatch.setattr(filter_service, "get_filtered_listings", fake_get_filtered_listings)
    monkeypatch.setattr(filter_service, "get_connection", no_real_connection)
    return calls


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def assert_accepted(client, db_calls, query, expected_filters):
    response = client.get(URL, query_string=query)
    assert response.status_code == 200
    assert response.get_json()["filters"] == expected_filters
    assert db_calls == [expected_filters]


def assert_rejected(client, db_calls, query):
    response = client.get(URL, query_string=query)
    assert response.status_code == 400
    assert response.get_json()["error"]
    assert db_calls == []


# ---------- Allowed and made-up values ----------

# FLT-01: every allowed category is accepted.
@pytest.mark.parametrize("category", CATEGORIES)
def test_flt_01_allowed_category(client, db_calls, category):
    assert_accepted(client, db_calls, {"category": category}, {"category": [category]})


# FLT-02: every allowed color is accepted.
@pytest.mark.parametrize("color", COLORS)
def test_flt_02_allowed_color(client, db_calls, color):
    assert_accepted(client, db_calls, {"color": color}, {"color": [color]})


# FLT-03: every allowed department is accepted.
@pytest.mark.parametrize("department", DEPARTMENTS)
def test_flt_03_allowed_department(client, db_calls, department):
    assert_accepted(client, db_calls, {"department": department}, {"department": [department]})


# FLT-04: made-up category, color and department values are rejected.
@pytest.mark.parametrize("name, value", [
    ("category", "shoes"),
    ("category", "shirt"),
    ("color", "teal"),
    ("color", "grey"),
    ("department", "menswear"),
    ("department", "kids"),
])
def test_flt_04_made_up_value(client, db_calls, name, value):
    assert_rejected(client, db_calls, {name: value})


# ---------- Multiple picks, case, repeats, blanks ----------

# FLT-05: several picks for one filter are all kept, in order.
@pytest.mark.parametrize("name, values", [
    ("category", ["shirts", "bottoms"]),
    ("color", ["blue", "red", "black"]),
    ("department", ["mens", "unisex"]),
])
def test_flt_05_multiple_values(client, db_calls, name, values):
    assert_accepted(client, db_calls, {name: values}, {name: values})


# FLT-06: different filters can be combined in one search.
def test_flt_06_combined_filters(client, db_calls):
    query = {"category": "shirts", "color": "blue", "department": "womens",
             "storefront": ["3", "7"], "merch": "1"}
    expected = {"category": ["shirts"], "color": ["blue"], "department": ["womens"],
                "storefront_id": [3, 7], "merch": True}
    assert_accepted(client, db_calls, query, expected)


# FLT-07: upper case and surrounding spaces are cleaned up.
@pytest.mark.parametrize("name, raw, cleaned", [
    ("color", "Blue", "blue"),
    ("category", "SHIRTS", "shirts"),
    ("department", "  MeNs  ", "mens"),
])
def test_flt_07_case_and_spaces(client, db_calls, name, raw, cleaned):
    assert_accepted(client, db_calls, {name: raw}, {name: [cleaned]})


# FLT-08: repeated picks are only counted once.
def test_flt_08_repeats(client, db_calls):
    assert_accepted(client, db_calls, {"color": ["blue", "Blue", "BLUE", "red"]},
                    {"color": ["blue", "red"]})


# FLT-09: blank values are ignored.
@pytest.mark.parametrize("name", ["category", "color", "department", "storefront", "merch"])
@pytest.mark.parametrize("blank", ["", "   "])
def test_flt_09_blank_value(client, db_calls, name, blank):
    assert_accepted(client, db_calls, {name: blank}, {})


# FLT-10: a blank mixed with a real pick keeps only the real pick.
def test_flt_10_blank_with_real_value(client, db_calls):
    assert_accepted(client, db_calls, {"color": ["", "green"]}, {"color": ["green"]})


# FLT-11: one bad pick rejects the whole request, even next to a good one.
def test_flt_11_good_and_bad_mixed(client, db_calls):
    assert_rejected(client, db_calls, {"color": ["blue", "teal"]})


# ---------- Storefront ----------

# FLT-12: positive storefront numbers are accepted and turned into integers.
def test_flt_12_good_storefronts(client, db_calls):
    assert_accepted(client, db_calls, {"storefront": ["1", "42"]}, {"storefront_id": [1, 42]})


# FLT-13: storefronts that are not positive whole numbers are rejected.
@pytest.mark.parametrize("value", ["abc", "0", "-1", "1.5", "1 OR 1=1"])
def test_flt_13_bad_storefront(client, db_calls, value):
    assert_rejected(client, db_calls, {"storefront": value})


# ---------- Hampton merch checkbox ----------

# FLT-14: merch=1 turns the filter on.
def test_flt_14_merch_on(client, db_calls):
    assert_accepted(client, db_calls, {"merch": "1"}, {"merch": True})


# FLT-15: merch=0 leaves the filter off.
def test_flt_15_merch_off(client, db_calls):
    assert_accepted(client, db_calls, {"merch": "0"}, {})


# FLT-16: other merch values are rejected.
@pytest.mark.parametrize("value", ["2", "-1", "banana", "11", "1 OR 1=1"])
def test_flt_16_bad_merch(client, db_calls, value):
    assert_rejected(client, db_calls, {"merch": value})


# FLT-17: the word forms the code also allows work (the requirement only lists 1 and 0).
@pytest.mark.parametrize("value, expected", [
    ("true", {"merch": True}), ("yes", {"merch": True}), ("on", {"merch": True}),
    ("false", {}), ("no", {}), ("off", {}),
])
def test_flt_17_merch_word_forms(client, db_calls, value, expected):
    assert_accepted(client, db_calls, {"merch": value}, expected)


# ---------- Hidden listings (checks the SQL that would be run) ----------

# FLT-18: the hide rule is present with no filters and with every filter.
@pytest.mark.parametrize("filters", [
    {},
    {"category": ["shirts"]},
    {"color": ["blue"]},
    {"department": ["mens"]},
    {"storefront_id": [1]},
    {"merch": True},
    {"category": ["shirts"], "color": ["blue"], "department": ["mens"],
     "storefront_id": [1], "merch": True},
])
def test_flt_18_always_hides_deleted_and_inactive(filters):
    sql, _ = filter_service.build_filter_query(filters)
    assert "WHERE " + HIDE_RULE in sql
    # Conditions are only joined with AND, so no filter can undo the hide rule.
    assert " OR " not in sql


# ---------- Routes ----------

# FLT-19: a working search returns 200 with filters, count and listings.
def test_flt_19_success_response(client, db_calls):
    response = client.get(URL)
    assert response.status_code == 200
    assert response.get_json() == {"filters": {}, "count": 1, "listings": [FAKE_LISTING]}
    assert db_calls == [{}]


# FLT-20: a bad filter returns 400 with a clear message and skips the database.
def test_flt_20_bad_filter_skips_database(client, db_calls):
    response = client.get(URL, query_string={"department": "menswear"})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Unknown department: menswear"}
    assert db_calls == []


# FLT-21: a database error returns 500 without showing the real error.
def test_flt_21_database_error_is_hidden(client, monkeypatch):
    secret = 'password authentication failed for user "admin" at 10.0.0.5'

    def broken_database(filters):
        raise Exception(secret)

    monkeypatch.setattr(filter_service, "get_filtered_listings", broken_database)
    response = client.get(URL)
    assert response.status_code == 500
    assert response.get_json() == {"error": "Could not load listings. Please try again."}
    body = response.get_data(as_text=True)
    for leaked in ("password", "admin", "10.0.0.5"):
        assert leaked not in body


# FLT-22: /options returns the three fixed lists without using the database.
def test_flt_22_options(client, db_calls):
    response = client.get(OPTIONS_URL)
    assert response.status_code == 200
    assert response.get_json() == {"categories": CATEGORIES, "colors": COLORS,
                                   "departments": DEPARTMENTS}
    assert db_calls == []


# ---------- Security ----------

# FLT-23: SQL injection text in any filter is rejected before the database.
@pytest.mark.parametrize("name", ["category", "color", "department", "storefront", "merch"])
@pytest.mark.parametrize("attack", [
    "'; DROP TABLE listings; --",
    "blue' OR '1'='1",
    "1 OR 1=1",
])
def test_flt_23_sql_injection_rejected(client, db_calls, name, attack):
    assert_rejected(client, db_calls, {name: attack})


# FLT-24: values are sent as parameters and never pasted into the SQL text.
def test_flt_24_query_is_parameterized():
    attack = "'; DROP TABLE listings; --"
    sql, params = filter_service.build_filter_query({"color": [attack]})
    assert attack not in sql
    assert "l.color = ANY(%s)" in sql
    assert params == [[attack], filter_service.MAX_RESULTS]


# FLT-25: unknown parameter names (such as status) never reach the search.
def test_flt_25_unknown_parameters_ignored(client, db_calls):
    query = {"status": "DELETED", "user_id": "1", "limit": "100000"}
    assert_accepted(client, db_calls, query, {})


# FLT-26: a fake X-User-Id header changes nothing.
@pytest.mark.parametrize("user_id", ["1", "999999", "admin", "1 OR 1=1"])
def test_flt_26_fake_user_header(client, db_calls, user_id):
    query = {"color": "blue"}
    normal = client.get(URL, query_string=query)
    faked = client.get(URL, query_string=query, headers={"X-User-Id": user_id})
    assert faked.status_code == normal.status_code == 200
    assert faked.get_json() == normal.get_json()
    assert db_calls == [{"color": ["blue"]}, {"color": ["blue"]}]


# ---------- Known bugs ----------
# These are marked "expected to fail". Once a bug is fixed, pytest reports the
# test as failed (XPASS) to remind you to delete its xfail line.

# FLT-27: odd "digit" input in storefront should give 400, but crashes with 500.
@pytest.mark.parametrize("value", ["²", "9" * 5000], ids=["superscript-two", "5000-digits"])
def test_flt_27_storefront_crash(client, db_calls, monkeypatch, value):
    # Let Flask answer with a 500, as it would for a real user.
    monkeypatch.setitem(app.config, "TESTING", False)
    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    assert_rejected(client, db_calls, {"storefront": value})


# FLT-28: a bad merch value should be rejected even when a good one follows it.
def test_flt_28_bad_merch_before_good(client, db_calls):
    assert_rejected(client, db_calls, {"merch": ["banana", "1"]})


# FLT-29: when merch is repeated, the last value sent should win.
def test_flt_29_last_merch_value_wins(client, db_calls):
    assert_accepted(client, db_calls, {"merch": ["1", "0", "1"]}, {"merch": True})