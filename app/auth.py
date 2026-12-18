"""Sign in, sign out, and organization registration."""
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from . import compliance as C
from .db import audit, get_db
from .security import RateLimiter, safe_redirect_target
from .seo import page_meta

bp = Blueprint("auth", __name__)
limiter = RateLimiter(max_hits=10, window_seconds=15 * 60)

REG_FIELDS = [
    "full_name", "job_title", "email", "phone", "org_name", "org_type", "tax_id", "website",
    "address_line1", "address_line2", "city", "state", "postal_code", "country", "pi_name", "pi_email",
    "research_description",
]
# Used so a login for an unknown email takes about as long as one for a real account.
_DUMMY_HASH = generate_password_hash("not-a-real-password")


def _start_session(user_id: int) -> None:
    keep = {k: session[k] for k in ("return_to", "age_verified") if k in session}
    session.clear()  # new session on login: avoids session fixation
    session.permanent = True
    session["user_id"] = user_id
    session.update(keep)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user and request.method == "GET":
        return redirect(url_for("admin.dashboard" if g.is_admin else "account.dashboard"))
    meta = page_meta(title="Sign in", noindex=True, path="/login")
    if request.method == "GET":
        return render_template("pages/login.html", meta=meta, email="", error=None)

    limiter.check()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    db = get_db()
    user = db.execute("SELECT id, password_hash, role FROM users WHERE email = ?", (email,)).fetchone()
    ok = check_password_hash(user["password_hash"] if user else _DUMMY_HASH, password)
    if not user or not ok:
        return render_template("pages/login.html", meta=meta, email=email,
                               error="Email or password is incorrect."), 401
    _start_session(user["id"])
    with db:
        db.execute("UPDATE users SET last_login_at = datetime('now') WHERE id = ?", (user["id"],))
        audit(db, user["id"], "login", "user", user["id"])
    default = url_for("admin.dashboard" if user["role"] == "admin" else "account.dashboard")
    return redirect(safe_redirect_target(session.pop("return_to", None), default))


@bp.post("/logout")
def logout():
    age_ok = session.get("age_verified")
    session.clear()
    if age_ok:
        session["age_verified"] = True
    return redirect(url_for("public.home"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("account.dashboard"))
    meta = page_meta(title="Open a research account", noindex=True, path="/register")
    if request.method == "GET":
        return render_template("pages/register.html", meta=meta, f={"country": "US"}, errors=[])

    limiter.check()
    f = {k: request.form.get(k, "").strip() for k in [*REG_FIELDS, "password", "password_confirm", "attest",
                                                 "birth_month", "birth_day", "birth_year"]}
    f["email"] = f["email"].lower()
    f["country"] = f["country"] or "US"
    errors = C.validate_registration(f)
    db = get_db()
    if not errors and db.execute("SELECT 1 FROM users WHERE email = ?", (f["email"],)).fetchone():
        errors.append("An account with that email already exists. Sign in instead.")
    if errors:
        f.pop("password"), f.pop("password_confirm")
        return render_template("pages/register.html", meta=meta, f=f, errors=errors), 422

    born, _ = C.parse_birthday(f["birth_month"], f["birth_day"], f["birth_year"])
    free_email = 1 if C.is_free_email(f["email"]) else 0
    with db:
        cur = db.execute(
            """INSERT INTO organizations (name, org_type, tax_id, website, address_line1, address_line2, city, state,
               postal_code, country, pi_name, pi_email, research_description, free_email_flag, attestation_version,
               attested_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,datetime('now'))""",
            (f["org_name"], f["org_type"], f["tax_id"], f["website"] or None, f["address_line1"],
             f["address_line2"] or None, f["city"], f["state"], f["postal_code"], f["country"], f["pi_name"],
             f["pi_email"], f["research_description"], free_email, C.ATTESTATION_VERSION),
        )
        org_id = cur.lastrowid
        cur = db.execute(
            "INSERT INTO users (email, password_hash, full_name, job_title, phone, date_of_birth, organization_id) "
            "VALUES (?,?,?,?,?,?,?)",
            (f["email"], generate_password_hash(f["password"]), f["full_name"], f["job_title"] or None,
             f["phone"] or None, born.isoformat(), org_id),
        )
        user_id = cur.lastrowid
        audit(db, user_id, "register", "organization", org_id,
              {"attestation_version": C.ATTESTATION_VERSION, "free_email": bool(free_email)})

    _start_session(user_id)
    flash("Application received. We will verify your organization before ordering opens.", "success")
    return redirect(url_for("account.dashboard"))
