"""pep: B2B research-use-only peptide supply site (Flask)."""
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, render_template

from . import compliance, db, security
from .seo import page_meta

ERROR_TEXT = {
    403: ("Form expired", "Your form session expired. Go back, reload the page and try again."),
    404: ("Page not found", "That page does not exist."),
    429: ("Too many attempts", "Too many attempts. Wait a few minutes and try again."),
    500: ("Something went wrong", "Something went wrong on our side. Please try again."),
}


def money(cents) -> str:
    return f"${int(cents) / 100:,.2f}"


def payments_can_pay(order):
    from .payments import can_pay_by_card
    return can_pay_by_card(order)


def payments_mode():
    from .payments import stripe_mode
    return stripe_mode()


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    production = os.environ.get("APP_ENV") == "production"

    secret = os.environ.get("SECRET_KEY")
    if not secret:
        if production:
            raise RuntimeError("SECRET_KEY must be set in production")
        secret = secrets.token_hex(32)

    app.config.update(
        SECRET_KEY=secret,
        DATABASE=db.default_database(app.root_path),
        BASE_URL=os.environ.get("BASE_URL", "http://localhost:5000"),
        SITE_NAME=os.environ.get("SITE_NAME", "Pep Research Supply"),
        SESSION_COOKIE_NAME="pep_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=production,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        MAX_CONTENT_LENGTH=200 * 1024,
        DISABLE_RATE_LIMIT=False,
        AGE_GATE=True,
        # Optional Stripe card payments: off unless all three are set (see app/payments.py).
        STRIPE_ENABLED=os.environ.get("STRIPE_ENABLED") == "1",
        STRIPE_SECRET_KEY=os.environ.get("STRIPE_SECRET_KEY", ""),
        STRIPE_WEBHOOK_SECRET=os.environ.get("STRIPE_WEBHOOK_SECRET", ""),
        STRIPE_CURRENCY=os.environ.get("STRIPE_CURRENCY", "usd"),
    )
    if test_config:
        app.config.update(test_config)

    if os.environ.get("TRUST_PROXY") == "1":
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)

    # Order matters: load the user first so error pages can render the signed-in header.
    app.before_request(security.load_user)
    app.before_request(security.check_csrf)
    from . import age
    app.before_request(age.require_age)
    app.after_request(security.security_headers)

    from markupsafe import Markup

    def _icon(path):
        return Markup('<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" '
                      f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{path}</svg>')

    icons = {
        "shield": _icon('<path d="M12 3l7 3v5c0 4.5-3 8.3-7 10-4-1.7-7-5.5-7-10V6z"/>'),
        "arrow": _icon('<path d="M5 12h14M13 6l6 6-6 6"/>'),
        "search": _icon('<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>'),
        "check": _icon('<path d="M5 12.5l4.5 4.5L19 7.5"/>'),
        "flask": _icon('<path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3"/>'),
        "doc": _icon('<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>'),
        "box": _icon('<path d="M3 7.5L12 3l9 4.5v9L12 21l-9-4.5z"/><path d="M3 7.5l9 4.5 9-4.5M12 12v9"/>'),
    }

    @app.context_processor
    def template_globals():
        return {
            "icons": icons,
            "shield": icons["shield"],
            "csrf_token": security.csrf_token,
            "can_pay_by_card": payments_can_pay,
            "stripe_mode": payments_mode,
            "money": money,
            "ORG_TYPES": compliance.ORG_TYPES,
            "ATTESTATION_TEXT": compliance.ATTESTATION_TEXT,
            "FLAG_LABELS": compliance.FLAG_LABELS,
            "site_name": app.config["SITE_NAME"],
            "year": datetime.now(timezone.utc).year,
        }

    @app.template_filter("fromjson")
    def fromjson(value):
        try:
            return json.loads(value or "[]")
        except (TypeError, ValueError):
            return []

    @app.template_filter("label")
    def label(value: str) -> str:
        return (value or "").replace("_", " ")

    def render_error(code):
        title, message = ERROR_TEXT[code]
        return render_template("pages/error.html", meta=page_meta(title=title, noindex=True),
                               code=code, title=title, message=message), code

    for code in (403, 404, 429):
        app.register_error_handler(code, lambda e, c=code: render_error(c))

    @app.errorhandler(500)
    def server_error(e):
        app.logger.exception(e)
        return render_error(500)

    from .account import bp as account_bp
    from .admin import bp as admin_bp
    from .auth import bp as auth_bp
    from .public import bp as public_bp
    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(account_bp, url_prefix="/account")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(age.bp)
    from . import payments
    app.register_blueprint(payments.bp)

    from .seed import register_cli
    register_cli(app)

    return app
