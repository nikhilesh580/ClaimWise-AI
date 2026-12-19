import secrets
from flask import session, request
from flask_login import current_user
from app.extensions import db
from app.models.analytics import AnalyticsEvent

def track_event(event_type, path=None):
    visitor_id = session.get("cw_visitor_id")
    if not visitor_id:
        visitor_id = secrets.token_urlsafe(24)
        session["cw_visitor_id"] = visitor_id

    user_id = current_user.id if current_user.is_authenticated else None

    event = AnalyticsEvent(
        event_type=event_type,
        visitor_id=visitor_id,
        user_id=user_id,
        path=path or request.path
    )
    db.session.add(event)
    db.session.commit()
