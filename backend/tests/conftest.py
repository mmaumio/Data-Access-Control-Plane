import os

# Tests run on in-memory SQLite by default. CI sets DATABASE_URL to a real Postgres service.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("LLM_MODEL", "")
os.environ.setdefault("LANGSMITH_TRACING", "false")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Dataset  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def login(client):
    def _login(name: str) -> dict[str, str]:
        r = client.post(
            "/api/auth/login", json={"email": f"{name}@example.com", "password": "demo"}
        )
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _login


@pytest.fixture
def dataset_id():
    def _id(name: str) -> int:
        with SessionLocal() as db:
            return db.scalar(select(Dataset.id).where(Dataset.name == name))

    return _id


GOOD_PURPOSE = "Reconcile desk P&L against the general ledger for month-end close"
