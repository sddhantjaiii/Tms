import os

import bcrypt as bcrypt_lib
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://postgres:test@localhost:5433/postgres"
)
os.environ["DATABASE_URL"] = TEST_URL
os.environ["AUTH_SECRET"] = "test-secret-0123456789-0123456789ab"  # ≥32 bytes (RFC 7518)

from app.db.base import Base  # noqa: E402
from app.db import models  # noqa: E402


@pytest.fixture(scope="session")
def engine():
    eng = create_engine(TEST_URL)
    with eng.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    conn = engine.connect()
    tx = conn.begin()
    Session = sessionmaker(bind=conn, expire_on_commit=False, autoflush=False)
    session = Session()
    yield session
    try:
        session.close()
    finally:
        tx.rollback()
        conn.close()


def _hash(pw: str) -> str:
    return bcrypt_lib.hashpw(pw.encode(), bcrypt_lib.gensalt(rounds=4)).decode()


@pytest.fixture
def org(db):
    """priti <- satish <- siddhant <- {shivam, saket, paras}.
    siddhant is intentionally NOT admin here — tests flip is_admin when needed."""
    users = {}
    def mk(name, manager=None, admin=False):
        u = models.User(
            name=name.capitalize(), email=f"{name}@klypup.com",
            password_hash=_hash(f"pw-{name}"), is_admin=admin,
            manager_id=users[manager].id if manager else None,
        )
        db.add(u); db.flush()
        users[name] = u
        return u
    mk("priti"); mk("satish", "priti"); mk("siddhant", "satish", admin=False)
    mk("shivam", "siddhant"); mk("saket", "siddhant"); mk("paras", "siddhant")
    # flush, not commit: the outer per-test transaction is rolled back in teardown;
    # data is visible to this session/connection only (API calls share it via the
    # get_db override below).
    db.flush()
    return users


@pytest.fixture
def client(db):
    # app.core.deps is created in Task 8; only tests that request `client`
    # touch this import.
    from app.main import app
    from app.core.deps import get_db

    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.pop(get_db, None)


def login(client, name: str):
    res = client.post("/api/auth/login",
                      json={"email": f"{name}@klypup.com", "password": f"pw-{name}"})
    assert res.status_code == 200, res.text
    return client


_SEED_VALUES = [
    ("customer_first", "Customer first", "ti-heart", "bdg-blue", "standard"),
    ("velocity", "Velocity", "ti-rocket", "bdg-teal", "standard"),
    ("ownership", "Ownership", "ti-shield-check", "bdg-purple", "standard"),
    ("people", "People", "ti-users", "bdg-coral", "standard"),
    ("be_bold", "Be bold", "ti-bolt", "bdg-amber", "leadership"),
    ("community", "Community", "ti-plant-2", "bdg-green", "standard"),
]


def seed_values(db) -> dict[str, "models.CompanyValue"]:
    """Plain importable helper (NOT a fixture): inserts the 6 company values and
    returns {key: CompanyValue}. Tests call this directly."""
    out = {}
    for i, (key, label, icon, color, tier) in enumerate(_SEED_VALUES):
        v = models.CompanyValue(key=key, label=label, icon=icon, color_class=color,
                                tier=tier, active=True, sort_order=i)
        db.add(v)
        out[key] = v
    db.flush()
    return out
