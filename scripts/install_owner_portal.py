from pathlib import Path
from datetime import datetime
import shutil

ROOT = Path.cwd()
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
backup = ROOT / "backups" / f"before_owner_portal_{stamp}"

files_to_backup = [
    "app/__init__.py",
    "app/auth/routes.py",
    "app/admin/routes.py",
    "app/admin/decorators.py",
    "app/templates/admin/dashboard.html",
]

for name in files_to_backup:
    source = ROOT / name
    if source.exists():
        target = backup / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

files = {}

files["app/models/analytics.py"] = '''
from datetime import datetime, timezone
from app.extensions import db

class AnalyticsEvent(db.Model):
    __tablename__ = "analytics_events"

    id = db.Column(db.Integer, primary_key=True)
    event_type = db.Column(db.String(50), nullable=False, index=True)
    visitor_id = db.Column(db.String(80), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    path = db.Column(db.String(255), nullable=False, default="/")
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True
    )
'''

files["app/analytics.py"] = '''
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
'''

files["app/admin/decorators.py"] = '''
from functools import wraps
from flask import abort, redirect, url_for
from flask_login import current_user

def admin_required(view_function):
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("admin.login"))
        if current_user.role != "ADMIN":
            abort(403)
        return view_function(*args, **kwargs)
    return wrapped_view
'''

files["app/admin/routes.py"] = '''
from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user, login_user, logout_user
from sqlalchemy import func, distinct
from app.extensions import db
from app.models.user import User
from app.models.analytics import AnalyticsEvent
from app.analytics import track_event
from app.admin.decorators import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        if current_user.role == "ADMIN":
            return redirect(url_for("admin.dashboard"))
        logout_user()

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password) and user.role == "ADMIN":
            login_user(user)
            flash("Admin login successful.", "success")
            return redirect(url_for("admin.dashboard"))

        flash("Invalid admin email or password.", "danger")

    return render_template("admin/login.html")


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    total_users = User.query.filter_by(role="USER").count()

    total_visitors = db.session.query(
        func.count(distinct(AnalyticsEvent.visitor_id))
    ).scalar() or 0

    page_views = AnalyticsEvent.query.filter_by(
        event_type="page_view"
    ).count()

    registrations = AnalyticsEvent.query.filter_by(
        event_type="registration_completed"
    ).count()

    registration_visitors = db.session.query(
        func.count(distinct(AnalyticsEvent.visitor_id))
    ).filter_by(event_type="registration_completed").scalar() or 0

    conversion = round(
        registration_visitors * 100 / total_visitors, 1
    ) if total_visitors else 0

    today = date.today()
    today_visitors = db.session.query(
        func.count(distinct(AnalyticsEvent.visitor_id))
    ).filter(func.date(AnalyticsEvent.created_at) == today).scalar() or 0

    recent_events = AnalyticsEvent.query.order_by(
        AnalyticsEvent.created_at.desc()
    ).limit(15).all()

    return render_template(
        "admin/dashboard.html",
        admin=current_user,
        total_users=total_users,
        total_visitors=total_visitors,
        page_views=page_views,
        registrations=registrations,
        conversion=conversion,
        today_visitors=today_visitors,
        recent_events=recent_events,
        claims_available=False
    )


@admin_bp.route("/users")
@admin_required
def users():
    user_list = User.query.filter_by(role="USER").order_by(
        User.created_at.desc()
    ).limit(200).all()

    return render_template("admin/users.html", users=user_list)


@admin_bp.route("/visitors")
@admin_required
def visitors():
    events = AnalyticsEvent.query.order_by(
        AnalyticsEvent.created_at.desc()
    ).limit(200).all()

    registration_views = {
        e.visitor_id for e in AnalyticsEvent.query.filter_by(
            event_type="register_view"
        ).all()
    }
    completed = {
        e.visitor_id for e in AnalyticsEvent.query.filter_by(
            event_type="registration_completed"
        ).all()
    }

    abandoned = len(registration_views - completed)

    return render_template(
        "admin/visitors.html",
        events=events,
        abandoned=abandoned
    )


@admin_bp.route("/logout", methods=["POST"])
@admin_required
def logout():
    logout_user()
    flash("Admin logged out successfully.", "success")
    return redirect(url_for("admin.login"))
'''

files["app/__init__.py"] = '''
from flask import Flask, render_template, jsonify, request
from flask_login import current_user
from config import Config
from app.extensions import db, login_manager, csrf

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_PROTECTION"] = "strong"

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access this page."
    login_manager.login_message_category = "warning"

    from app.models.user import User
    from app.models.analytics import AnalyticsEvent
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
'''

files["app/templates/admin/layout.html"] = '''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{% block title %}Owner Control Center{% endblock %} | ClaimWise AI</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<style>
:root{--navy:#14243a;--teal:#0d9488;--bg:#f3f6fa}
body{background:var(--bg);font-family:Arial,sans-serif;color:#1e293b}
.sidebar{background:var(--navy);color:white;min-height:100vh;width:250px;position:fixed;left:0;top:0;padding:25px 16px}
.brand{font-size:21px;font-weight:800;padding:8px 12px 30px}
.sidebar a{display:block;color:#cbd5e1;text-decoration:none;padding:12px;border-radius:9px;margin:5px 0}
.sidebar a:hover,.sidebar a.active{background:#263d59;color:white}
.main{margin-left:250px;padding:30px;max-width:1600px}
.stat{background:white;border:1px solid #e5eaf0;border-radius:15px;padding:22px;height:100%;box-shadow:0 4px 15px #14243a08}
.stat small{color:#64748b}
.stat h2{font-weight:800;margin:12px 0 0}
.panel{background:white;border:1px solid #e5eaf0;border-radius:15px;padding:22px}
@media(max-width:800px){.sidebar{position:relative;width:100%;min-height:auto}.main{margin-left:0;padding:16px}}
</style>
</head>
<body>
<aside class="sidebar">
<div class="brand">CLAIMWISE <span style="color:#5eead4">AI</span></div>
<div class="text-uppercase small text-secondary px-2">Owner Portal</div>
<a href="{{ url_for('admin.dashboard') }}">▦ &nbsp; Overview</a>
<a href="{{ url_for('admin.visitors') }}">◉ &nbsp; Visitor Analytics</a>
<a href="{{ url_for('admin.users') }}">♙ &nbsp; User Management</a>
<a href="{{ url_for('admin.dashboard') }}#claims">▤ &nbsp; Claims Monitoring</a>
<hr class="border-secondary">
<div class="small text-secondary px-2 mb-2">SIGNED IN AS</div>
<div class="px-2 fw-semibold">{{ current_user.name }}</div>
<form method="POST" action="{{ url_for('admin.logout') }}" class="mt-4 px-2">
<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
<button class="btn btn-outline-light btn-sm w-100">Secure Logout</button>
</form>
</aside>
<main class="main">
<div class="d-flex justify-content-between align-items-center mb-4">
<div><div class="text-uppercase small fw-bold" style="color:var(--teal)">Independent Administration</div>
<h3 class="fw-bold mb-0">{% block heading %}Owner Control Center{% endblock %}</h3></div>
<span class="badge text-bg-success">ADMIN</span>
</div>
{% with messages=get_flashed_messages(with_categories=true) %}
{% for category,message in messages %}
<div class="alert alert-{{ category }}">{{ message }}</div>
{% endfor %}
{% endwith %}
{% block content %}{% endblock %}
</main>
</body>
</html>
'''

files["app/templates/admin/dashboard.html"] = '''
{% extends "admin/layout.html" %}
{% block title %}Overview{% endblock %}
{% block heading %}Platform Overview{% endblock %}
{% block content %}
<p class="text-secondary mb-4">Welcome, {{ admin.name }}. Monitor real activity recorded by ClaimWise AI.</p>
<div class="row g-3 mb-4">
<div class="col-sm-6 col-xl-3"><div class="stat"><small>Unique Visitors</small><h2>{{ total_visitors }}</h2></div></div>
<div class="col-sm-6 col-xl-3"><div class="stat"><small>Page Views</small><h2>{{ page_views }}</h2></div></div>
<div class="col-sm-6 col-xl-3"><div class="stat"><small>Registered Users</small><h2>{{ total_users }}</h2></div></div>
<div class="col-sm-6 col-xl-3"><div class="stat"><small>Registrations Tracked</small><h2>{{ registrations }}</h2></div></div>
<div class="col-sm-6 col-xl-3"><div class="stat"><small>Today's Visitors</small><h2>{{ today_visitors }}</h2></div></div>
<div class="col-sm-6 col-xl-3"><div class="stat"><small>Visitor-to-Registration</small><h2>{{ conversion }}%</h2></div></div>
</div>
<div class="panel mb-4">
<h5 class="fw-bold">Registration Funnel</h5>
<p class="text-secondary mb-1">Unique visitors who completed registration divided by unique visitors recorded.</p>
<div class="progress" style="height:13px"><div class="progress-bar" style="width:{{ [conversion,100]|min }}%;background:#0d9488"></div></div>
<div class="small text-secondary mt-2">{{ registrations }} registration completion events recorded.</div>
</div>
<div class="panel mb-4">
<h5 class="fw-bold">Claims Monitoring</h5>
{% if claims_available %}
<p>Claims module connected.</p>
{% else %}
<p class="text-secondary mb-0">Claims database module has not been implemented yet. No claim totals are fabricated. This section will connect when claim submission is built.</p>
{% endif %}
</div>
<div class="panel">
<h5 class="fw-bold mb-3">Recent Platform Activity</h5>
<div class="table-responsive"><table class="table align-middle">
<thead><tr><th>Event</th><th>Page</th><th>Visitor reference</th><th>Time</th></tr></thead>
<tbody>
{% for event in recent_events %}
<tr><td>{{ event.event_type }}</td><td>{{ event.path }}</td><td><code>{{ event.visitor_id[:12] }}…</code></td><td>{{ event.created_at.strftime("%d %b %Y %H:%M") }}</td></tr>
{% else %}
<tr><td colspan="4" class="text-secondary">No analytics events yet. New visits will appear here.</td></tr>
{% endfor %}
</tbody></table></div>
</div>
{% endblock %}
'''

files["app/templates/admin/users.html"] = '''
{% extends "admin/layout.html" %}
{% block title %}Users{% endblock %}
{% block heading %}User Management{% endblock %}
{% block content %}
<div class="panel">
<div class="d-flex justify-content-between mb-3"><h5 class="fw-bold">Registered User Accounts</h5><span class="badge text-bg-secondary">{{ users|length }} shown</span></div>
<div class="table-responsive"><table class="table align-middle">
<thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Registered</th></tr></thead>
<tbody>{% for user in users %}
<tr><td>{{ user.name }}</td><td>{{ user.email }}</td><td>{{ user.role }}</td><td>{{ user.created_at.strftime("%d %b %Y") if user.created_at else "—" }}</td></tr>
{% else %}<tr><td colspan="4" class="text-secondary">No registered users found.</td></tr>{% endfor %}</tbody>
</table></div>
</div>
{% endblock %}
'''

files["app/templates/admin/visitors.html"] = '''
{% extends "admin/layout.html" %}
{% block title %}Visitor Analytics{% endblock %}
{% block heading %}Visitor Analytics{% endblock %}
{% block content %}
<div class="row g-3 mb-4">
<div class="col-md-4"><div class="stat"><small>Incomplete Registration Sessions*</small><h2>{{ abandoned }}</h2></div></div>
<div class="col-md-8"><div class="stat"><small>Privacy note</small><p class="mb-0 mt-2">Visitors who have not registered are represented by anonymous session references, not guessed identities.</p></div></div>
</div>
<div class="panel">
<h5 class="fw-bold">Recent Events</h5>
<div class="table-responsive"><table class="table">
<thead><tr><th>Event</th><th>Page</th><th>Visitor</th><th>User ID</th><th>Time</th></tr></thead>
<tbody>{% for event in events %}
<tr><td>{{ event.event_type }}</td><td>{{ event.path }}</td><td><code>{{ event.visitor_id[:12] }}…</code></td><td>{{ event.user_id or "Anonymous" }}</td><td>{{ event.created_at.strftime("%d %b %Y %H:%M") }}</td></tr>
{% else %}<tr><td colspan="5">No events recorded yet.</td></tr>{% endfor %}</tbody>
</table></div>
<p class="small text-secondary mb-0">*This is an estimate based on sessions that viewed the registration page without a recorded completion event. Browser/session changes can affect attribution.</p>
</div>
{% endblock %}
'''

for name, content in files.items():
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.lstrip(), encoding="utf-8")

# Add explicit registration-completion and successful-login events.
auth_path = ROOT / "app/auth/routes.py"
auth = auth_path.read_text(encoding="utf-8")

if "from app.analytics import track_event" not in auth:
    auth = auth.replace(
        "from app.models.user import User",
        "from app.models.user import User\nfrom app.analytics import track_event"
    )

auth = auth.replace(
    "db.session.commit()\n            login_user(user)\n            flash(\"Your account has been created successfully.\", \"success\")",
    "db.session.commit()\n            login_user(user)\n            track_event(\"registration_completed\")\n            flash(\"Your account has been created successfully.\", \"success\")"
)

auth = auth.replace(
    "login_user(user)\n            flash(\"Welcome back!\", \"success\")",
    "login_user(user)\n            track_event(\"login_success\")\n            flash(\"Welcome back!\", \"success\")"
)

auth_path.write_text(auth, encoding="utf-8")

print("Owner Portal files installed.")
print("Backup:", backup)
