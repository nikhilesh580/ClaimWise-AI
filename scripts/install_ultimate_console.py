from pathlib import Path
from datetime import datetime, timedelta, date
import shutil

ROOT = Path.cwd()
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUP = ROOT / "backups" / f"before_ultimate_console_{STAMP}"
BACKUP.mkdir(parents=True, exist_ok=True)

FILES = [
    "app/admin/routes.py",
    "app/templates/admin/layout.html",
    "app/templates/admin/dashboard.html",
    "app/templates/admin/users.html",
    "app/templates/admin/visitors.html",
]

for name in FILES:
    p = ROOT / name
    if p.exists():
        dest = BACKUP / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest)

def write(name, content):
    p = ROOT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content.strip() + "\n", encoding="utf-8")
    print("UPDATED:", name)

write("app/admin/routes.py", r'''
from datetime import date, datetime, timedelta, timezone
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user, login_user, logout_user
from sqlalchemy import func, distinct
from app.extensions import db
from app.models.user import User
from app.models.analytics import AnalyticsEvent
from app.admin.decorators import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def get_traffic(days=7):
    today = date.today()
    labels, visits, registrations = [], [], []

    for offset in range(days - 1, -1, -1):
        current_day = today - timedelta(days=offset)
        labels.append(current_day.strftime("%d %b"))

        visits.append(
            AnalyticsEvent.query.filter(
                func.date(AnalyticsEvent.created_at) == current_day,
                AnalyticsEvent.event_type.in_(["page_view", "register_view"])
            ).count()
        )

        registrations.append(
            AnalyticsEvent.query.filter(
                func.date(AnalyticsEvent.created_at) == current_day,
                AnalyticsEvent.event_type == "registration_completed"
            ).count()
        )

    return labels, visits, registrations


def get_top_pages():
    return db.session.query(
        AnalyticsEvent.path,
        func.count(AnalyticsEvent.id).label("views")
    ).filter(
        AnalyticsEvent.event_type.in_(["page_view", "register_view"])
    ).group_by(
        AnalyticsEvent.path
    ).order_by(
        func.count(AnalyticsEvent.id).desc()
    ).limit(8).all()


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

    page_views = AnalyticsEvent.query.filter(
        AnalyticsEvent.event_type.in_(["page_view", "register_view"])
    ).count()

    registrations = AnalyticsEvent.query.filter_by(
        event_type="registration_completed"
    ).count()

    registration_visitors = db.session.query(
        func.count(distinct(AnalyticsEvent.visitor_id))
    ).filter_by(event_type="registration_completed").scalar() or 0

    register_page_visitors = db.session.query(
        func.count(distinct(AnalyticsEvent.visitor_id))
    ).filter_by(event_type="register_view").scalar() or 0

    conversion = round(
        registration_visitors * 100 / register_page_visitors, 1
    ) if register_page_visitors else 0

    today = date.today()
    today_visitors = db.session.query(
        func.count(distinct(AnalyticsEvent.visitor_id))
    ).filter(
        func.date(AnalyticsEvent.created_at) == today
    ).scalar() or 0

    labels, visits, registrations_chart = get_traffic(7)

    recent_events = AnalyticsEvent.query.order_by(
        AnalyticsEvent.created_at.desc()
    ).limit(12).all()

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
        chart_labels=labels,
        chart_visits=visits,
        chart_registrations=registrations_chart
    )


@admin_bp.route("/analytics")
@admin_required
def analytics():
    period = request.args.get("period", "7")
    if period not in ("7", "30"):
        period = "7"

    labels, visits, registrations = get_traffic(int(period))
    pages = get_top_pages()

    total_views = sum(visits)
    total_registrations = sum(registrations)

    return render_template(
        "admin/analytics.html",
        period=period,
        chart_labels=labels,
        chart_visits=visits,
        chart_registrations=registrations,
        pages=pages,
        total_views=total_views,
        total_registrations=total_registrations
    )


@admin_bp.route("/users")
@admin_required
def users():
    search = request.args.get("q", "").strip()

    query = User.query.filter_by(role="USER")

    if search:
        query = query.filter(
            db.or_(
                User.name.ilike(f"%{search}%"),
                User.email.ilike(f"%{search}%")
            )
        )

    user_list = query.order_by(
        User.created_at.desc()
    ).limit(200).all()

    total_users = User.query.filter_by(role="USER").count()

    return render_template(
        "admin/users.html",
        users=user_list,
        search=search,
        total_users=total_users
    )


@admin_bp.route("/visitors")
@admin_required
def visitors():
    events = AnalyticsEvent.query.order_by(
        AnalyticsEvent.created_at.desc()
    ).limit(200).all()

    total_visitors = db.session.query(
        func.count(distinct(AnalyticsEvent.visitor_id))
    ).scalar() or 0

    total_views = AnalyticsEvent.query.filter(
        AnalyticsEvent.event_type.in_(["page_view", "register_view"])
    ).count()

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

    estimated_incomplete = len(registration_views - completed)

    return render_template(
        "admin/visitors.html",
        events=events,
        total_visitors=total_visitors,
        total_views=total_views,
        abandoned=estimated_incomplete
    )


@admin_bp.route("/claims")
@admin_required
def claims():
    return render_template("admin/claims.html")


@admin_bp.route("/settings")
@admin_required
def settings():
    return render_template("admin/settings.html", admin=current_user)


@admin_bp.route("/logout", methods=["POST"])
@admin_required
def logout():
    logout_user()
    flash("Admin logged out successfully.", "success")
    return redirect(url_for("admin.login"))
''')

write("app/templates/admin/layout.html", r'''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{% block title %}Owner Console{% endblock %} | ClaimWise AI</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<link rel="stylesheet" href="{{ url_for('static', filename='css/admin.css') }}">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>
:root {
 --bg:#07090e;--surface:#101620;--surface2:#151e2b;
 --cyan:#00e5d4;--blue:#399bff;--muted:#8997aa;
 --line:rgba(0,229,212,.13);
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg)!important;color:#edf5ff!important;font-family:Inter,Arial,sans-serif}
.sidebar{width:255px;position:fixed;inset:0 auto 0 0;background:#090e15!important;border-right:1px solid var(--line);padding:24px 16px;z-index:10;overflow-y:auto}
.brand{font-size:21px;font-weight:900;letter-spacing:1px;padding:8px 10px 5px}
.brand span{color:var(--cyan)}
.brand-sub{font-size:10px;letter-spacing:3px;color:#708196;padding:0 11px 30px}
.nav-label{font-size:10px;letter-spacing:2px;color:#627186;padding:15px 12px 7px}
.sidebar a{display:flex;align-items:center;gap:13px;text-decoration:none;color:#9aa9ba;padding:12px 13px;border-radius:10px;margin:4px 0;font-size:13px;font-weight:600;transition:.2s}
.sidebar a:hover,.sidebar a.active{color:#fff;background:linear-gradient(100deg,rgba(0,229,212,.15),rgba(57,155,255,.06));border:1px solid var(--line)}
.sidebar a.active{box-shadow:inset 3px 0 var(--cyan)}
.nav-icon{width:20px;text-align:center;color:var(--cyan);font-size:17px}
.main{margin-left:255px;padding:30px 34px;max-width:1800px;min-height:100vh}
.topbar{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:28px}
.eyebrow{font-size:10px;letter-spacing:2.3px;color:var(--cyan);font-weight:800;text-transform:uppercase}
.page-title{font-size:27px;font-weight:800;margin:5px 0 0}
.admin-chip{border:1px solid var(--line);background:#101923;padding:9px 14px;border-radius:30px;color:var(--cyan);font-size:11px;font-weight:800}
.panel,.stat{background:linear-gradient(145deg,#131c29,#0d131c)!important;border:1px solid #1e2b3b!important;border-radius:16px;padding:21px;box-shadow:0 10px 35px #0003}
.stat{height:100%;position:relative;overflow:hidden}
.stat:after{content:"";position:absolute;width:90px;height:90px;right:-40px;top:-40px;background:var(--cyan);filter:blur(70px);opacity:.15}
.stat-label{font-size:11px;color:#9aa9ba;letter-spacing:.7px}
.stat-value{font-size:30px;font-weight:800;margin-top:13px;color:#f1f8ff}
.stat-icon{font-size:19px;color:var(--cyan);margin-bottom:15px}
.panel-title{font-size:15px;font-weight:750;color:#edf5ff;margin-bottom:5px}
.panel-sub{font-size:11px;color:var(--muted)}
.table{--bs-table-bg:transparent;--bs-table-color:#dce8f5;--bs-table-border-color:#253143}
.table th{font-size:10px;letter-spacing:1px;text-transform:uppercase;color:var(--cyan);padding:13px}
.table td{font-size:12px;padding:13px;vertical-align:middle}
.table tbody tr:hover td{background:#162332}
.form-control,.form-select{background:#0a111a!important;border:1px solid #263548!important;color:#e9f4ff!important}
.btn-cyan{background:linear-gradient(110deg,#00d9c6,#278dff);color:#061018;font-weight:800;border:0;border-radius:9px;padding:10px 16px}
.btn-cyan:hover{color:#fff;box-shadow:0 0 22px #00e5d444}
.status-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#00e5a0;margin-right:7px}
.muted{color:var(--muted)}
.progress{background:#202b39}
.progress-bar{background:linear-gradient(90deg,var(--cyan),var(--blue))}
@media(max-width:850px){.sidebar{position:relative;width:100%;height:auto}.main{margin-left:0;padding:20px 14px}.topbar{align-items:flex-start}.page-title{font-size:22px}}
</style>
{% block head %}{% endblock %}
</head>
<body>
<aside class="sidebar">
 <div class="brand">CLAIMWISE <span>AI</span></div>
 <div class="brand-sub">OWNER CONTROL SYSTEM</div>
 <div class="nav-label">WORKSPACE</div>
 <a class="{% if request.endpoint == 'admin.dashboard' %}active{% endif %}" href="{{ url_for('admin.dashboard') }}"><span class="nav-icon">◈</span> Overview</a>
 <a class="{% if request.endpoint == 'admin.analytics' %}active{% endif %}" href="{{ url_for('admin.analytics') }}"><span class="nav-icon">▥</span> Analytics</a>
 <div class="nav-label">MANAGEMENT</div>
 <a class="{% if request.endpoint == 'admin.visitors' %}active{% endif %}" href="{{ url_for('admin.visitors') }}"><span class="nav-icon">◎</span> Visitor Monitoring</a>
 <a class="{% if request.endpoint == 'admin.users' %}active{% endif %}" href="{{ url_for('admin.users') }}"><span class="nav-icon">♙</span> User Management</a>
 <a class="{% if request.endpoint == 'admin.claims' %}active{% endif %}" href="{{ url_for('admin.claims') }}"><span class="nav-icon">▤</span> Claims Center</a>
 <div class="nav-label">SYSTEM</div>
 <a class="{% if request.endpoint == 'admin.settings' %}active{% endif %}" href="{{ url_for('admin.settings') }}"><span class="nav-icon">⚙</span> Settings</a>
 <div style="margin-top:30px;border-top:1px solid #202b39;padding-top:18px">
  <div class="nav-label">SIGNED IN AS</div>
  <div class="px-2 fw-bold small">{{ current_user.name }}</div>
  <div class="px-2 muted" style="font-size:10px;margin-top:4px">OWNER / ADMINISTRATOR</div>
  <form method="POST" action="{{ url_for('admin.logout') }}" class="mt-3 px-2">
   <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
   <button class="btn btn-outline-light btn-sm w-100">↗ Secure Logout</button>
  </form>
 </div>
</aside>
<main class="main">
 <header class="topbar">
  <div><div class="eyebrow">CLAIMWISE AI / ADMINISTRATION</div><h1 class="page-title">{% block heading %}Owner Console{% endblock %}</h1></div>
  <div class="admin-chip"><span class="status-dot"></span> SYSTEM ACTIVE</div>
 </header>
 {% with messages=get_flashed_messages(with_categories=true) %}
 {% for category,message in messages %}<div class="alert alert-{{ category }}">{{ message }}</div>{% endfor %}
 {% endwith %}
 {% block content %}{% endblock %}
 <footer class="text-center muted mt-5" style="font-size:10px;letter-spacing:1px">CLAIMWISE AI · OWNER CONSOLE · PRIVATE ADMIN AREA</footer>
</main>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
{% block scripts %}{% endblock %}
</body>
</html>
''')

write("app/templates/admin/dashboard.html", r'''
{% extends "admin/layout.html" %}
{% block title %}Overview{% endblock %}
{% block heading %}Command Center{% endblock %}
{% block content %}
<div class="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-4">
 <div class="muted small">Welcome back, {{ admin.name }}. Here is your platform activity.</div>
 <a class="btn btn-cyan btn-sm" href="{{ url_for('admin.analytics') }}">Explore Analytics ↗</a>
</div>
<div class="row g-3 mb-4">
 {% for label,value,icon in [
 ('UNIQUE VISITORS',total_visitors,'◎'),
 ('TOTAL PAGE VIEWS',page_views,'▥'),
 ('REGISTERED USERS',total_users,'♙'),
 ('REGISTRATION EVENTS',registrations,'✚'),
 ('TODAY VISITORS',today_visitors,'◷'),
 ('REGISTRATION CONVERSION',conversion|string + '%','↗')
 ] %}
 <div class="col-6 col-xl-4 col-xxl-2"><div class="stat"><div class="stat-icon">{{ icon }}</div><div class="stat-label">{{ label }}</div><div class="stat-value">{{ value }}</div></div></div>
 {% endfor %}
</div>
<div class="row g-3 mb-4">
 <div class="col-xl-8"><div class="panel h-100">
  <div class="panel-title">Platform Traffic</div><div class="panel-sub mb-3">Daily recorded page views · Last 7 days</div>
  <div style="height:270px"><canvas id="trafficChart"></canvas></div>
 </div></div>
 <div class="col-xl-4"><div class="panel h-100">
  <div class="panel-title">Registration Activity</div><div class="panel-sub mb-3">Daily completed registration events</div>
  <div style="height:270px"><canvas id="registrationChart"></canvas></div>
 </div></div>
</div>
<div class="row g-3">
 <div class="col-xl-8"><div class="panel">
  <div class="panel-title mb-3">Recent Platform Activity</div>
  <div class="table-responsive"><table class="table align-middle mb-0">
   <thead><tr><th>Event</th><th>Page</th><th>Visitor reference</th><th>Time</th></tr></thead>
   <tbody>{% for event in recent_events %}
   <tr><td><span class="status-dot"></span>{{ event.event_type }}</td><td>{{ event.path }}</td><td><code>{{ event.visitor_id[:12] }}…</code></td><td>{{ event.created_at.strftime("%d %b %H:%M") }}</td></tr>
   {% else %}<tr><td colspan="4" class="muted">No events recorded yet.</td></tr>{% endfor %}</tbody>
  </table></div>
 </div></div>
 <div class="col-xl-4"><div class="panel h-100">
  <div class="panel-title mb-3">System Modules</div>
  <div class="d-grid gap-3">
   <a class="btn btn-outline-info text-start" href="{{ url_for('admin.analytics') }}">▥ &nbsp; Platform Analytics →</a>
   <a class="btn btn-outline-info text-start" href="{{ url_for('admin.visitors') }}">◎ &nbsp; Visitor Monitoring →</a>
   <a class="btn btn-outline-info text-start" href="{{ url_for('admin.users') }}">♙ &nbsp; User Directory →</a>
   <a class="btn btn-outline-info text-start" href="{{ url_for('admin.claims') }}">▤ &nbsp; Claims Center →</a>
  </div>
  <p class="muted small mt-4 mb-0">Claims data will appear only after the actual claim database and workflow are implemented.</p>
 </div></div>
</div>
{% endblock %}
{% block scripts %}
<script>
const labels={{ chart_labels|tojson }};
const visits={{ chart_visits|tojson }};
const regs={{ chart_registrations|tojson }};
Chart.defaults.color='#94a3b8';
Chart.defaults.borderColor='rgba(148,163,184,.12)';
new Chart(document.getElementById('trafficChart'),{
 type:'line',
 data:{labels,datasets:[{label:'Page views',data:visits,borderColor:'#00e5d4',backgroundColor:'rgba(0,229,212,.10)',fill:true,tension:.4,pointRadius:3}]},
 options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{y:{beginAtZero:true,ticks:{precision:0}}}}
});
new Chart(document.getElementById('registrationChart'),{
 type:'bar',
 data:{labels,datasets:[{label:'Registrations',data:regs,backgroundColor:'rgba(57,155,255,.75)',borderRadius:6}]},
 options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{y:{beginAtZero:true,ticks:{precision:0}}}}
});
</script>
{% endblock %}
''')

write("app/templates/admin/analytics.html", r'''
{% extends "admin/layout.html" %}
{% block title %}Analytics{% endblock %}
{% block heading %}Analytics Intelligence{% endblock %}
{% block content %}
<div class="d-flex justify-content-between align-items-center flex-wrap gap-3 mb-4">
 <div class="muted small">Explore recorded traffic and registration activity.</div>
 <div class="d-flex gap-2">
  <a class="btn btn-sm {% if period == '7' %}btn-cyan{% else %}btn-outline-info{% endif %}" href="{{ url_for('admin.analytics',period=7) }}">7 Days</a>
  <a class="btn btn-sm {% if period == '30' %}btn-cyan{% else %}btn-outline-info{% endif %}" href="{{ url_for('admin.analytics',period=30) }}">30 Days</a>
 </div>
</div>
<div class="row g-3 mb-4">
 <div class="col-md-6"><div class="stat"><div class="stat-label">RECORDED PAGE VIEWS IN PERIOD</div><div class="stat-value">{{ total_views }}</div></div></div>
 <div class="col-md-6"><div class="stat"><div class="stat-label">REGISTRATION EVENTS IN PERIOD</div><div class="stat-value">{{ total_registrations }}</div></div></div>
</div>
<div class="panel mb-4">
 <div class="panel-title">Traffic & Registration Trends</div><div class="panel-sub mb-3">Actual daily database event counts</div>
 <div style="height:330px"><canvas id="combinedChart"></canvas></div>
</div>
<div class="panel">
 <div class="panel-title mb-3">Most Visited Pages</div>
 <div class="table-responsive"><table class="table">
 <thead><tr><th>Page path</th><th>Recorded views</th></tr></thead>
 <tbody>{% for path,views in pages %}
 <tr><td>{{ path }}</td><td>{{ views }}</td></tr>
 {% else %}<tr><td colspan="2">No page analytics recorded.</td></tr>{% endfor %}</tbody>
 </table></div>
</div>
{% endblock %}
{% block scripts %}
<script>
new Chart(document.getElementById('combinedChart'),{
 type:'line',
 data:{labels:{{ chart_labels|tojson }},datasets:[
 {label:'Page views',data:{{ chart_visits|tojson }},borderColor:'#00e5d4',backgroundColor:'rgba(0,229,212,.08)',fill:true,tension:.35},
 {label:'Registrations',data:{{ chart_registrations|tojson }},borderColor:'#399bff',backgroundColor:'rgba(57,155,255,.08)',fill:false,tension:.35}
 ]},
 options:{responsive:true,maintainAspectRatio:false,interaction:{intersect:false,mode:'index'},scales:{y:{beginAtZero:true,ticks:{precision:0}}}}
});
</script>
{% endblock %}
''')

write("app/templates/admin/users.html", r'''
{% extends "admin/layout.html" %}
{% block title %}Users{% endblock %}
{% block heading %}User Intelligence{% endblock %}
{% block content %}
<div class="row g-3 mb-4">
 <div class="col-md-4"><div class="stat"><div class="stat-label">TOTAL REGISTERED USERS</div><div class="stat-value">{{ total_users }}</div></div></div>
 <div class="col-md-8"><div class="panel h-100"><form method="GET" class="d-flex gap-2 h-100 align-items-center">
  <input class="form-control" name="q" value="{{ search }}" placeholder="Search by user name or email...">
  <button class="btn btn-cyan">Search</button>
  <a class="btn btn-outline-light" href="{{ url_for('admin.users') }}">Reset</a>
 </form></div></div>
</div>
<div class="panel">
 <div class="panel-title mb-3">Registered Account Directory <span class="muted">({{ users|length }} displayed)</span></div>
 <div class="table-responsive"><table class="table">
 <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Registration Date</th></tr></thead>
 <tbody>{% for user in users %}
 <tr><td class="fw-bold">{{ user.name }}</td><td>{{ user.email }}</td><td><span class="badge text-bg-secondary">{{ user.role }}</span></td><td>{{ user.created_at.strftime("%d %b %Y") if user.created_at else "—" }}</td></tr>
 {% else %}<tr><td colspan="4">No matching accounts found.</td></tr>{% endfor %}</tbody>
 </table></div>
</div>
{% endblock %}
''')

write("app/templates/admin/visitors.html", r'''
{% extends "admin/layout.html" %}
{% block title %}Visitors{% endblock %}
{% block heading %}Visitor Intelligence{% endblock %}
{% block content %}
<div class="row g-3 mb-4">
 <div class="col-md-4"><div class="stat"><div class="stat-label">UNIQUE VISITOR REFERENCES</div><div class="stat-value">{{ total_visitors }}</div></div></div>
 <div class="col-md-4"><div class="stat"><div class="stat-label">RECORDED PAGE VIEWS</div><div class="stat-value">{{ total_views }}</div></div></div>
 <div class="col-md-4"><div class="stat"><div class="stat-label">ESTIMATED INCOMPLETE REGISTRATIONS*</div><div class="stat-value">{{ abandoned }}</div></div></div>
</div>
<div class="panel mb-4">
 <div class="panel-title">Visitor Activity Timeline</div>
 <div class="panel-sub">Recent anonymous and registered-user events</div>
 <div class="table-responsive mt-3"><table class="table">
 <thead><tr><th>Event</th><th>Page</th><th>Visitor reference</th><th>Account</th><th>Timestamp</th></tr></thead>
 <tbody>{% for event in events %}
 <tr><td>{{ event.event_type }}</td><td>{{ event.path }}</td><td><code>{{ event.visitor_id[:12] }}…</code></td><td>{{ event.user_id or "Anonymous" }}</td><td>{{ event.created_at.strftime("%d %b %Y %H:%M") }}</td></tr>
 {% else %}<tr><td colspan="5">No activity recorded.</td></tr>{% endfor %}</tbody>
 </table></div>
</div>
<p class="muted small">*Estimate only: session changes and browser changes can affect attribution. Visitors are not identified through fingerprinting or guessed identities. This page does not represent a real-time active-user count.</p>
{% endblock %}
''')

write("app/templates/admin/claims.html", r'''
{% extends "admin/layout.html" %}
{% block title %}Claims Center{% endblock %}
{% block heading %}Claims Command Center{% endblock %}
{% block content %}
<div class="panel mb-4">
 <div class="d-flex align-items-center gap-3 mb-3">
  <div style="font-size:32px;color:#00e5d4">▤</div>
  <div><div class="panel-title">Claims Management Module</div><div class="panel-sub">Dedicated workspace for insurance claim operations</div></div>
 </div>
 <div class="alert alert-info bg-transparent border-info text-info">
  The claims database and submission workflow are not connected yet. Live claim statistics, claim records and AI analysis will appear here after those modules are implemented.
 </div>
 <div class="row g-3">
  {% for title,desc in [('Claim Registry','Central list of submitted claims'),('Claim Status','Submitted, pending and reviewed stages'),('AI Analysis','Explainable validation and anomaly indicators'),('Reports','Verified claim reports and summaries')] %}
  <div class="col-md-6"><div class="stat"><div class="panel-title">{{ title }}</div><div class="panel-sub mt-2">{{ desc }}</div><div class="mt-3 muted small">Awaiting claims module integration</div></div></div>
  {% endfor %}
 </div>
</div>
{% endblock %}
''')

write("app/templates/admin/settings.html", r'''
{% extends "admin/layout.html" %}
{% block title %}Settings{% endblock %}
{% block heading %}System Settings{% endblock %}
{% block content %}
<div class="row g-3">
 <div class="col-lg-6"><div class="panel h-100">
  <div class="panel-title mb-3">Administrator Profile</div>
  <div class="stat-label">ADMIN NAME</div><div class="fw-bold mb-3">{{ admin.name }}</div>
  <div class="stat-label">ADMIN EMAIL</div><div class="fw-bold mb-3">{{ admin.email }}</div>
  <div class="stat-label">ACCESS ROLE</div><div class="fw-bold">OWNER / {{ admin.role }}</div>
 </div></div>
 <div class="col-lg-6"><div class="panel h-100">
  <div class="panel-title mb-3">Security Information</div>
  <p class="muted small">Administrator access is protected by role-based authorization and password hashing.</p>
  <p class="muted small">Never share administrator passwords or secret keys.</p>
  <p class="muted small">Before deployment, configure production secrets, HTTPS, secure cookies and disable Flask debug mode.</p>
 </div></div>
</div>
{% endblock %}
''')

print("\nBACKUP:", BACKUP)
print("OWNER CONSOLE FILES INSTALLED.")
