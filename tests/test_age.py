from datetime import date

import pytest

from app import compliance as C
from tests.conftest import csrf, register


@pytest.fixture
def gated(app):
    app.config["AGE_GATE"] = True
    return app.test_client()


def test_age_math_on_birthday_boundary():
    today = date(2026, 12, 18)
    assert C.is_of_age(date(2005, 12, 18), today)      # 21 today
    assert not C.is_of_age(date(2005, 12, 19), today)  # 21 tomorrow


def test_parse_birthday_rejects_impossible_dates():
    assert C.parse_birthday("2", "30", "1990")[1]
    assert C.parse_birthday("1", "1", "2999")[1]
    assert C.parse_birthday("x", "1", "1990")[1]
    assert C.parse_birthday("2", "29", "2000")[0] == date(2000, 2, 29)


def test_pages_redirect_to_age_check(gated):
    for path in ["/", "/catalog", "/login", "/register"]:
        resp = gated.get(path)
        assert resp.status_code == 302 and "/age-verification" in resp.headers["Location"], path


def test_robots_sitemap_and_policies_are_not_gated(gated):
    for path in ["/robots.txt", "/sitemap.xml", "/terms", "/research-use-policy", "/age-verification"]:
        assert gated.get(path).status_code == 200, path


def test_adult_passes_and_is_sent_back(gated):
    token = csrf(gated, "/age-verification")
    resp = gated.post("/age-verification", data={"_csrf": token, "birth_month": "4", "birth_day": "12",
                                                 "birth_year": "1990", "next": "/catalog"})
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/catalog")
    assert gated.get("/catalog").status_code == 200


def test_under_21_is_denied_for_the_session(gated):
    token = csrf(gated, "/age-verification")
    year = str(date.today().year - 18)
    resp = gated.post("/age-verification", data={"_csrf": token, "birth_month": "1", "birth_day": "1",
                                                 "birth_year": year})
    assert resp.status_code == 403 and "can't enter" in resp.get_data(as_text=True)
    assert gated.get("/age-verification").status_code == 403  # cannot simply retry
    assert gated.get("/").status_code == 302


def test_open_redirect_blocked(gated):
    token = csrf(gated, "/age-verification")
    resp = gated.post("/age-verification", data={"_csrf": token, "birth_month": "4", "birth_day": "12",
                                                 "birth_year": "1990", "next": "//evil.example/x"})
    assert "evil.example" not in resp.headers["Location"]


def test_registration_requires_21(client):
    resp = register(client, birth_year=str(date.today().year - 20))
    assert resp.status_code == 422 and "21 or older" in resp.get_data(as_text=True)


def test_registration_stores_birthday(client, db):
    register(client)
    assert db.execute("SELECT date_of_birth FROM users WHERE email = 'ada@lab.university.edu'").fetchone()[0] == "1988-04-12"
