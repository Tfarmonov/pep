"""Security: CSRF, response headers, rate limiting, current user, access decorators."""
import hmac
import secrets
import time
from functools import wraps

from flask import abort, current_app, flash, g, redirect, request, session, url_for

from .db import get_db

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; form-action 'self'; "
    "frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
)


def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(24)
    return session["csrf"]


def check_csrf():
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    if request.endpoint == "payments.stripe_webhook":  # verified by Stripe's signature instead
        return
    sent = request.form.get("_csrf") or request.headers.get("X-CSRF-Token") or ""
    expected = session.get("csrf", "")
    # An empty stored token must never match an empty submitted one.
    if not expected or not hmac.compare_digest(sent, expected):
        abort(403)


def security_headers(resp):
    csp = CSP
    if current_app.config.get("STRIPE_ENABLED"):
        csp = csp.replace("form-action 'self'", "form-action 'self' https://checkout.stripe.com")
    resp.headers.setdefault("Content-Security-Policy", csp)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if request.is_secure:
        resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return resp


class RateLimiter:
    """In-memory fixed-window limiter per IP. Use a shared store (e.g. Redis) with several workers."""

    def __init__(self, max_hits: int, window_seconds: int):
        self.max_hits, self.window, self.hits = max_hits, window_seconds, {}

    def check(self):
        from flask import current_app
        if current_app.config.get("DISABLE_RATE_LIMIT"):
            return
        key, now = request.remote_addr or "?", time.monotonic()
        count, reset = self.hits.get(key, (0, now + self.window))
        if reset < now:
            count, reset = 0, now + self.window
        count += 1
        self.hits[key] = (count, reset)
        if count > self.max_hits:
            abort(429)


def load_user():
    g.user = g.org = None
    g.is_admin = g.is_approved = False
    g.cart_count = 0
    uid = session.get("user_id")
    if not uid:
        return
    db = get_db()
    user = db.execute(
        "SELECT id, email, full_name, job_title, phone, role, organization_id, date_of_birth FROM users WHERE id = ?", (uid,)
    ).fetchone()
    if user is None:
        session.clear()
        return
    g.user = user
    g.is_admin = user["role"] == "admin"
    if user["organization_id"]:
        g.org = db.execute("SELECT * FROM organizations WHERE id = ?", (user["organization_id"],)).fetchone()
    g.is_approved = bool(g.org and g.org["status"] == "approved")
    if g.is_approved:
        g.cart_count = db.execute(
            "SELECT COALESCE(SUM(qty), 0) FROM cart_items WHERE user_id = ?", (uid,)
        ).fetchone()[0]


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            session["return_to"] = request.full_path.rstrip("?")
            flash("Sign in to continue.", "info")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def approved_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not g.is_approved:
            flash("Ordering opens once your organization is verified.", "warning")
            return redirect(url_for("account.dashboard"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not g.is_admin:
            abort(404)
        return view(*args, **kwargs)
    return wrapped


def safe_redirect_target(target: str | None, fallback: str) -> str:
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return fallback
