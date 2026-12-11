# tests/conftest.py
# Shared setup for the tests in this folder (test_admin_access.py, test_auth.py, test_discover.py).
# Puts the project root (for app.py) and backend/ (for config, controllers, services) on the
# Python path, and provides the `client` and `fake_connection` fixtures those tests use.
# The startup database migration is skipped and the database is faked, so no Postgres is needed.

import os
import sys
from unittest.mock import patch

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for path in (ROOT, os.path.join(ROOT, "backend")):
    if path not in sys.path:
        sys.path.insert(0, path)

with patch("init_db.create_vault_tables"):
    from app import create_app


@pytest.fixture
def client():
    with patch("init_db.create_vault_tables"):
        app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


class FakeCursor:
    def __init__(self, connection):
        self.connection = connection
        self.queries = []

    def execute(self, query, params=None):
        self.queries.append((query, params))

    def fetchone(self):
        return self.connection.fetchone_value

    def fetchall(self):
        return self.connection.fetchall_value

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class FakeConnection:
    def __init__(self, fetchone_value=None, fetchall_value=None):
        self.fetchone_value = fetchone_value
        self.fetchall_value = fetchall_value if fetchall_value is not None else []
        self.committed = False
        self.rolled_back = False
        self.closed = False
        self.cursors = []

    def cursor(self, *args, **kwargs):
        cur = FakeCursor(self)
        self.cursors.append(cur)
        return cur

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def fake_connection():
    """Returns a factory: fake_connection(fetchone_value=..., fetchall_value=...)."""
    return FakeConnection
