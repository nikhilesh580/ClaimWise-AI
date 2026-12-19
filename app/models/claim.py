import secrets
from datetime import datetime, timezone
from app.extensions import db


class Claim(db.Model):
    __tablename__ = "claims"

    id = db.Column(db.Integer, primary_key=True)
    claim_ref = db.Column(db.String(24), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    policy_number = db.Column(db.String(80), nullable=False)
    claim_type = db.Column(db.String(60), nullable=False)
    provider_name = db.Column(db.String(150), nullable=False)
    admission_date = db.Column(db.Date, nullable=False)
    discharge_date = db.Column(db.Date, nullable=True)
    claimed_amount = db.Column(db.Numeric(12, 2), nullable=False)
    description = db.Column(db.Text, nullable=False)

    status = db.Column(db.String(30), nullable=False, default="Submitted")
    ai_summary = db.Column(db.Text, nullable=False, default="")
    admin_note = db.Column(db.Text, nullable=False, default="")

    created_at = db.Column(
        db.DateTime, nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime, nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    user = db.relationship(
        "User",
        backref=db.backref("claims", lazy=True)
    )

    @staticmethod
    def generate_reference():
        return "CW-" + secrets.token_hex(6).upper()
