import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
import os
import re
import sys

from app import create_app
from app.extensions import db
from app.models.user import User


def create_admin():
    name = os.getenv("ADMIN_NAME", "").strip()
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")

    if not name or len(name) > 100:
        print("ERROR: Invalid admin name.")
        return 1

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        print("ERROR: Invalid admin email.")
        return 1

    if len(password) < 12:
        print("ERROR: Admin password must contain at least 12 characters.")
        return 1

    app = create_app()

    with app.app_context():
        existing = User.query.filter_by(email=email).first()

        if existing:
            print("ERROR: This email already exists.")
            print("Use a separate email for the initial Admin account.")
            return 1

        admin = User(
            name=name,
            email=email,
            role="ADMIN"
        )
        admin.set_password(password)

        db.session.add(admin)
        db.session.commit()

        print("SUCCESS: Admin account created.")
        print("Admin email:", email)
        print("Role: ADMIN")
        print("Password: not displayed")

    return 0


if __name__ == "__main__":
    try:
        sys.exit(create_admin())
    finally:
        os.environ.pop("ADMIN_PASSWORD", None)