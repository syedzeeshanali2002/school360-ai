from __future__ import annotations

import os

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://school360@/school360_test?host=/tmp/opencode&port=55432",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "test-only-secret-key"
os.environ["WHATSAPP_PROVIDER"] = "mock"
os.environ["PAYMENT_PROVIDER"] = "mock"
os.environ["AI_PROVIDER"] = "mock"
os.environ["EMAIL_PROVIDER"] = "console"
os.environ["STORAGE_PROVIDER"] = "local"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import app.models  # noqa: F401,E402  (register all tables on Base.metadata)
from app.db.base import Base  # noqa: E402
from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from tests.helpers import create_org  # noqa: E402


def _assert_test_database() -> None:
    database = engine.url.database or ""
    if "test" not in database:
        raise RuntimeError(f"Refusing to run tests against non-test database: {database}")


@pytest.fixture(scope="session", autouse=True)
def _schema():
    _assert_test_database()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def _disable_rate_limits(monkeypatch):
    monkeypatch.setattr("app.api.v1.auth.rate_limit", lambda *args, **kwargs: None)


@pytest.fixture
def db() -> Session:
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
        autoflush=False,
    )
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


class _RollbackClient(TestClient):
    """TestClient that discards uncommitted changes from failed requests.

    Production sessions are closed (and rolled back) after every request; tests reuse a
    single savepoint-scoped session, so we mirror that behaviour explicitly.
    """

    def __init__(self, *args, db: Session, **kwargs):
        super().__init__(*args, **kwargs)
        self._test_db = db

    def request(self, method, url, **kwargs):  # type: ignore[override]
        response = super().request(method, url, **kwargs)
        if response.status_code >= 400:
            self._test_db.rollback()
        return response


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with _RollbackClient(app, db=db) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def org(client):
    return create_org(client)
