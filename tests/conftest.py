import re

import pytest

from app import create_app
from app.db import connect
from app.seed import seed

ADMIN_EMAIL = "admin@test.example"
ADMIN_PASSWORD = "admin-password-123"


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", ADMIN_EMAIL)
    monkeypatch.setenv("ADMIN_PASSWORD", ADMIN_PASSWORD)
    db_path = str(tmp_path / "test.db")
    app = create_app({"TESTING": True, "DATABASE": db_path, "DISABLE_RATE_LIMIT": True,
                      "BASE_URL": "https://example.test", "AGE_GATE": False})
    conn = connect(db_path)
    seed(conn, echo=lambda *_: None)
    conn.close()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    conn = connect(app.config["DATABASE"])
    yield conn
    conn.close()


def csrf(client, path="/login"):
    html = client.get(path).get_data(as_text=True)
    m = re.search(r'name="_csrf" value="([^"]+)"', html)
    assert m, f"no CSRF token on {path}"
    return m.group(1)


def login(client, email, password):
    return client.post("/login", data={"_csrf": csrf(client), "email": email, "password": password})


REGISTRATION = {
    "full_name": "Ada Researcher", "email": "ada@lab.university.edu", "password": "correct-horse-battery",
    "password_confirm": "correct-horse-battery", "org_name": "State University Biochem Lab",
    "org_type": "university", "tax_id": "12-3456789", "website": "https://lab.university.edu",
    "address_line1": "1 Science Hall", "city": "Springfield", "state": "IL", "postal_code": "62701",
    "country": "US", "pi_name": "Dr. Grace PI", "pi_email": "pi@lab.university.edu",
    "research_description": "In vitro receptor binding assays in cultured cell lines for method development.",
    "birth_month": "4", "birth_day": "12", "birth_year": "1988",
    "attest": "yes",
}


def register(client, **overrides):
    data = {**REGISTRATION, **overrides, "_csrf": csrf(client, "/register")}
    return client.post("/register", data=data)
