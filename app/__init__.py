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
        DATABASE=db.default_db_path(app.root_path),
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

    @app.context_processor
    def template_globals():
        return {
            "csrf_token": security.csrf_token,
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

    from .seed import register_cli
    register_cli(app)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    return app
