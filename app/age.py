"""Age gate: visitors confirm a date of birth showing they are 21 or older before using the site.

This is a self-declared check (the visitor types a birthday). It is not identity verification.
"""
from datetime import date

from flask import Blueprint, current_app, g, redirect, render_template, request, session, url_for

from . import compliance as C
from .security import RateLimiter, safe_redirect_target
from .seo import page_meta

bp = Blueprint("age", __name__)
limiter = RateLimiter(max_hits=20, window_seconds=15 * 60)

# Endpoints reachable without passing the gate.
EXEMPT = {"age.verify", "static", "public.robots", "public.sitemap", "public.terms", "public.research_use"}
SESSION_KEY = "age_verified"
DENIED_KEY = "age_denied"


def _user_is_of_age() -> bool:
    if g.user is None:
        return False
    if g.is_admin:
        return True  # staff accounts are created by the operator, not by sign-up
    dob = g.user["date_of_birth"] if "date_of_birth" in g.user.keys() else None
    return bool(dob) and C.is_of_age(date.fromisoformat(dob))


def require_age():
    """before_request hook. Runs after load_user."""
    if not current_app.config.get("AGE_GATE", True) or request.endpoint in EXEMPT or request.endpoint is None:
        return None
    if session.get(SESSION_KEY):
        return None
    if _user_is_of_age():
        session[SESSION_KEY] = True
        return None
    target = request.full_path.rstrip("?") if request.method == "GET" else "/"
    return redirect(url_for("age.verify", next=target))


@bp.route("/age-verification", methods=["GET", "POST"])
def verify():
    meta = page_meta(title="Age verification", noindex=True, path="/age-verification")
    next_url = safe_redirect_target(request.values.get("next"), url_for("public.home"))
    if session.get(SESSION_KEY):
        return redirect(next_url)
    if session.get(DENIED_KEY):
        return render_template("pages/age_verification.html", meta=meta, denied=True, f={}, error=None,
                               next_url=next_url, min_age=C.MIN_AGE), 403
    if request.method == "GET":
        return render_template("pages/age_verification.html", meta=meta, denied=False, f={}, error=None,
                               next_url=next_url, min_age=C.MIN_AGE)

    limiter.check()
    f = {k: request.form.get(k, "").strip() for k in ("birth_month", "birth_day", "birth_year")}
    born, error = C.parse_birthday(f["birth_month"], f["birth_day"], f["birth_year"])
    if error:
        return render_template("pages/age_verification.html", meta=meta, denied=False, f=f, error=error,
                               next_url=next_url, min_age=C.MIN_AGE), 422
    if not C.is_of_age(born):
        session[DENIED_KEY] = True
        return render_template("pages/age_verification.html", meta=meta, denied=True, f={}, error=None,
                               next_url=next_url, min_age=C.MIN_AGE), 403
    session[SESSION_KEY] = True
    session.permanent = True
    return redirect(next_url)
