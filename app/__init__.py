"""Spencer's Retail Limited — Marketing Commercial Approval Dashboard.

Flask application factory. SQLite by default via SQLAlchemy ORM; the
DATABASE_URL environment variable can point at SQL Server / PostgreSQL /
MySQL later without code changes.
"""
import os

from flask import Flask
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder=os.path.join(BASE_DIR, "templates"),
        static_folder=os.path.join(BASE_DIR, "static"),
    )
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "spencers.db")
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024  # 200 MB uploads
    app.config["UPLOAD_DIR"] = UPLOAD_DIR
    app.config["BACKUP_DIR"] = BACKUP_DIR
    app.config["JSON_SORT_KEYS"] = False

    for sub in ("artwork", "proofs", "documents"):
        os.makedirs(os.path.join(UPLOAD_DIR, sub), exist_ok=True)
    os.makedirs(BACKUP_DIR, exist_ok=True)

    db.init_app(app)

    from app.routes.dashboard import bp as dashboard_bp
    from app.routes.activities import bp as activities_bp
    from app.routes.vendors import bp as vendors_bp
    from app.routes.ratecards import bp as ratecards_bp
    from app.routes.masters import bp as masters_bp
    from app.routes.reports import bp as reports_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(activities_bp, url_prefix="/activities")
    app.register_blueprint(vendors_bp, url_prefix="/vendors")
    app.register_blueprint(ratecards_bp, url_prefix="/ratecards")
    app.register_blueprint(masters_bp, url_prefix="/masters")
    app.register_blueprint(reports_bp, url_prefix="/reports")

    from app.utils import fmt_date, fmt_datetime, inr

    app.jinja_env.filters["ddmmyyyy"] = fmt_date
    app.jinja_env.filters["ddmmyyyy_hm"] = fmt_datetime
    app.jinja_env.filters["inr"] = inr

    with app.app_context():
        db.create_all()

    return app
