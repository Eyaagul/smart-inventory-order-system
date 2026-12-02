"""Flask application factory, extension binding, error handlers, and CLI commands."""

import os

import click
from dotenv import load_dotenv
from flask import Flask
from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from app.config import CONFIG_MAP
from app.extensions import bcrypt, cors, db, jwt, migrate
from app.routes import register_blueprints
from app.utils.responses import error_response, success_response
from app.utils.validators import AppValidationError


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
    """Ensure SQLite enforces foreign key constraints during local tests."""
    module_name = getattr(type(dbapi_connection), "__module__", "")
    if "sqlite3" in module_name:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    if config_name != "testing":
        load_dotenv()

    env_name = config_name or os.getenv("FLASK_ENV", "development")
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])

    app = Flask(__name__)
    app.config.from_object(config_cls)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    bcrypt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )

    # Ensure models are imported so SQLAlchemy & Flask-Migrate register all metadata
    from app import models  # noqa: F401
    from app.models.user import User

    register_blueprints(app)
    _register_error_handlers(app)
    _register_jwt_handlers()
    _register_cli_commands(app, User)

    @app.get("/api/health")
    def health_check():
        try:
            db.session.execute(text("SELECT 1"))
            return success_response(
                data={"status": "healthy", "database": "connected"},
                status_code=200,
            )
        except Exception as exc:
            return error_response(
                f"Database health check failed: {exc}", status_code=503
            )

    return app


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppValidationError)
    def handle_validation_error(err: AppValidationError):
        return error_response(err.message, status_code=err.status_code, errors=err.errors)

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(_err: IntegrityError):
        db.session.rollback()
        return error_response(
            "Database integrity constraint violated (duplicate or referenced record)",
            status_code=409,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        return error_response(err.description or err.name, status_code=err.code or 400)

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        db.session.rollback()
        if app.config.get("DEBUG") or app.config.get("TESTING"):
            return error_response(f"Internal server error: {err}", status_code=500)
        return error_response("An unexpected internal server error occurred", status_code=500)


def _register_jwt_handlers() -> None:
    @jwt.unauthorized_loader
    def missing_token_callback(reason: str):
        return error_response(f"Authentication required: {reason}", status_code=401)

    @jwt.invalid_token_loader
    def invalid_token_callback(reason: str):
        return error_response(f"Invalid authentication token: {reason}", status_code=401)

    @jwt.expired_token_loader
    def expired_token_callback(_jwt_header, _jwt_payload):
        return error_response("Authentication token has expired", status_code=401)

    @jwt.revoked_token_loader
    def revoked_token_callback(_jwt_header, _jwt_payload):
        return error_response("Authentication token has been revoked", status_code=401)


def _register_cli_commands(app: Flask, user_model) -> None:
    @app.cli.command("seed-admin")
    @click.option("--username", default="admin", show_default=True)
    @click.option("--email", default="admin@smartinventory.local", show_default=True)
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def seed_admin(username: str, email: str, password: str):
        """Create an initial administrator user if one does not exist."""
        existing = user_model.query.filter(
            (user_model.username == username) | (user_model.email == email.lower())
        ).first()
        if existing:
            click.echo(f"User '{existing.username}' already exists.")
            return
        admin = user_model(
            username=username,
            email=email.lower(),
            role=user_model.ROLE_ADMIN,
            is_active=True,
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        click.echo(f"Admin user '{username}' created successfully.")
