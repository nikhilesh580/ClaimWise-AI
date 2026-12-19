import os
from flask import Flask, render_template, jsonify, request
import click
from flask_login import current_user
from config import Config
from app.extensions import db, login_manager, csrf

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_PROTECTION"] = "strong"
    app.config["MAX_CONTENT_LENGTH"] = 55 * 1024 * 1024

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access this page."
    login_manager.login_message_category = "warning"

    from app.models.user import User
    from app.models.analytics import AnalyticsEvent
    from app.models.claim import Claim
    from app.models.claim_document import ClaimDocument
    from app.auth.routes import auth_bp
    from app.user.routes import user_bp
    from app.admin.routes import admin_bp

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (ValueError, TypeError):
            return None

    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)

    @app.before_request
    def collect_visitor_analytics():
        if request.method != "GET":
            return
        if request.path.startswith(("/static/", "/admin/", "/health")):
            return

        from app.analytics import track_event

        event_type = (
            "register_view"
            if request.path == "/auth/register"
            else "page_view"
        )

        try:
            track_event(event_type)
        except Exception:
            db.session.rollback()
            app.logger.exception("Visitor analytics event could not be saved.")


    @app.cli.command("create-admin")
    def create_admin():
        """Create the first administrator using secure terminal prompts."""
        email = click.prompt("Administrator email").strip().lower()
        name = click.prompt("Administrator name").strip()
        password = click.prompt(
            "Administrator password",
            hide_input=True,
            confirmation_prompt=True
        )

        if not email or "@" not in email or len(email) > 150:
            raise click.ClickException("Enter a valid email address.")

        if not name or len(name) > 100:
            raise click.ClickException("Enter a valid administrator name.")

        if len(password) < 12:
            raise click.ClickException(
                "Administrator password must contain at least 12 characters."
            )

        existing = User.query.filter_by(email=email).first()

        if existing:
            raise click.ClickException(
                "This email already exists. No account was changed."
            )

        admin = User(
            name=name,
            email=email,
            role="ADMIN"
        )
        admin.set_password(password)

        db.session.add(admin)
        db.session.commit()

        click.echo("Administrator account created successfully.")
        click.echo("You can now sign in at /admin/login.")

    @app.cli.command("repair-admin")
    def repair_admin():
        """Securely create or repair the production administrator."""
        if os.getenv("RENDER", "").lower() != "true":
            raise click.ClickException(
                "This command can only run inside the Render environment."
            )

        email = click.prompt("Administrator email").strip().lower()
        name = click.prompt("Administrator name").strip()
        password = click.prompt(
            "New administrator password",
            hide_input=True,
            confirmation_prompt=True
        )

        if not email or "@" not in email or len(email) > 150:
            raise click.ClickException("Enter a valid email address.")

        if not name or len(name) > 100:
            raise click.ClickException("Enter a valid administrator name.")

        if len(password) < 12:
            raise click.ClickException(
                "Password must contain at least 12 characters."
            )

        admin = User.query.filter_by(email=email).first()

        if admin:
            admin.name = name
            admin.role = "ADMIN"
            admin.set_password(password)
            action = "Existing account repaired"
        else:
            admin = User(name=name, email=email, role="ADMIN")
            admin.set_password(password)
            db.session.add(admin)
            action = "Administrator account created"

        db.session.commit()
        click.echo(action + " successfully.")

    with app.app_context():
        db.create_all()

    @app.route("/")
    def home():
        return render_template("index.html")

    @app.route("/health")
    def health():
        return jsonify({
            "status": "healthy",
            "application": "ClaimWise AI"
        }), 200

    return app

