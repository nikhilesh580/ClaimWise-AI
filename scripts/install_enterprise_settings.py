from pathlib import Path
from datetime import datetime
import shutil
import re
import compileall

ROOT = Path.cwd()
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
backup = ROOT / "backups" / f"before_enterprise_settings_{stamp}"

targets = [
    "app/admin/routes.py",
    "app/templates/admin/layout.html",
    "app/templates/admin/settings.html",
    "app/static/css/admin.css",
]

for item in targets:
    source = ROOT / item
    if source.exists():
        destination = backup / item
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)

print("BACKUP:", backup)

routes_path = ROOT / "app/admin/routes.py"
routes = routes_path.read_text(encoding="utf-8")

if "def system_health():" not in routes:
    routes = routes.replace(
        "from flask import Blueprint, render_template, request, redirect, url_for, flash",
        "from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file\nimport csv\nimport io\nfrom sqlalchemy import text"
    )

    old_settings = '''@admin_bp.route("/settings")
@admin_required
def settings():
    return render_template("admin/settings.html", admin=current_user)
'''

    new_settings = '''@admin_bp.route("/settings", methods=["GET", "POST"])
@admin_required
def settings():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()

        if not name or len(name) < 2:
            flash("Please enter a valid administrator name.", "danger")
        elif not email or "@" not in email:
            flash("Please enter a valid email address.", "danger")
        else:
            existing = User.query.filter(
                User.email == email,
                User.id != current_user.id
            ).first()

            if existing:
                flash("This email is already registered.", "danger")
            else:
                current_user.name = name
                current_user.email = email
                db.session.commit()
                flash("Administrator profile updated.", "success")
                return redirect(url_for("admin.settings"))

    return render_template("admin/settings.html", admin=current_user)


@admin_bp.route("/reports")
@admin_required
def reports():
    return render_template("admin/reports.html")


@admin_bp.route("/reports/export.csv")
@admin_required
def export_report():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Event ID", "Event Type", "Visitor ID", "User ID", "Path", "Created At"])

    events = AnalyticsEvent.query.order_by(
        AnalyticsEvent.created_at.desc()
    ).limit(10000).all()

    for event in events:
        writer.writerow([
            event.id,
            event.event_type,
            event.visitor_id,
            event.user_id,
            event.path,
            event.created_at
        ])

    memory_file = io.BytesIO(output.getvalue().encode("utf-8-sig"))
    memory_file.seek(0)

    return send_file(
        memory_file,
        mimetype="text/csv",
        as_attachment=True,
        download_name="claimwise_analytics_report.csv"
    )


@admin_bp.route("/system-health")
@admin_required
def system_health():
    database_status = "Connected"
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        db.session.rollback()
        database_status = "Connection error"

    return render_template(
        "admin/system_health.html",
        database_status=database_status,
        application_status="Running",
        python_version=__import__("sys").version.split()[0],
        user_count=User.query.count(),
        event_count=AnalyticsEvent.query.count()
    )


@admin_bp.route("/activity")
@admin_required
def activity():
    events = AnalyticsEvent.query.order_by(
        AnalyticsEvent.created_at.desc()
    ).limit(300).all()

    return render_template("admin/activity.html", events=events)
'''

    if old_settings not in routes:
        raise RuntimeError("Existing settings route did not match. No route changes applied.")

    routes = routes.replace(old_settings, new_settings)
    routes_path.write_text(routes, encoding="utf-8")
    print("UPDATED: admin routes")

layout_path = ROOT / "app/templates/admin/layout.html"
layout = layout_path.read_text(encoding="utf-8")

layout = layout.replace(
    '<div class="nav-label">SYSTEM</div>',
    '''<div class="nav-label">INSIGHTS & REPORTS</div>
 <a class="{% if request.endpoint == 'admin.activity' %}active{% endif %}" href="{{ url_for('admin.activity') }}"><span class="nav-icon">◷</span> Activity Logs</a>
 <a class="{% if request.endpoint == 'admin.reports' %}active{% endif %}" href="{{ url_for('admin.reports') }}"><span class="nav-icon">▤</span> Reports & Export</a>
 <div class="nav-label">SYSTEM</div>
 <a class="{% if request.endpoint == 'admin.system_health' %}active{% endif %}" href="{{ url_for('admin.system_health') }}"><span class="nav-icon">♥</span> System Health</a>'''
)

layout = layout.replace(
    '<div class="admin-chip"><span class="status-dot"></span> SYSTEM ACTIVE</div>',
    '''<div class="d-flex align-items-center gap-2">
   <button type="button" class="theme-toggle" id="quickTheme" title="Change appearance">◐ Theme</button>
   <div class="admin-chip"><span class="status-dot"></span> SYSTEM ACTIVE</div>
  </div>'''
)

layout = layout.replace(
    '<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>',
    '''<script>
(function(){
 const root=document.documentElement;
 const saved=localStorage.getItem("cw_theme")||"dark";
 const accent=localStorage.getItem("cw_accent")||"cyan";
 function applyTheme(mode){
   const actual=mode==="system"?(matchMedia("(prefers-color-scheme: light)").matches?"light":"dark"):mode;
   root.dataset.theme=actual;
   root.dataset.themePreference=mode;
   localStorage.setItem("cw_theme",mode);
 }
 function applyAccent(value){
   const colors={cyan:"#00e5d4",blue:"#399bff",violet:"#a78bfa",green:"#34d399",orange:"#fb923c"};
   root.style.setProperty("--cyan",colors[value]||colors.cyan);
   localStorage.setItem("cw_accent",value);
 }
 applyTheme(saved);applyAccent(accent);
 window.ClaimWiseSettings={applyTheme,applyAccent};
 const btn=document.getElementById("quickTheme");
 if(btn)btn.addEventListener("click",()=>applyTheme(root.dataset.theme==="dark"?"light":"dark"));
})();
</script>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>'''
)

layout_path.write_text(layout, encoding="utf-8")
print("UPDATED: admin layout")

settings_template = r'''{% extends "admin/layout.html" %}
{% block title %}Control Center{% endblock %}
{% block heading %}Settings & Control Center{% endblock %}
{% block content %}
<div class="settings-intro panel mb-4">
 <div class="eyebrow">OWNER PREFERENCES</div>
 <h2 class="mt-2 fw-bold">Configure your workspace</h2>
 <p class="muted mb-0">Manage the appearance, security, notifications and integrations of ClaimWise AI.</p>
</div>

<div class="settings-shell">
 <nav class="settings-nav panel">
  <div class="nav-label">PREFERENCES</div>
  <button class="setting-tab active" data-tab="general">⚙ General</button>
  <button class="setting-tab" data-tab="appearance">◐ Appearance</button>
  <button class="setting-tab" data-tab="notifications">♧ Notifications</button>
  <div class="nav-label">ADMINISTRATION</div>
  <button class="setting-tab" data-tab="profile">♙ Administrator Profile</button>
  <button class="setting-tab" data-tab="security">♜ Security Center</button>
  <button class="setting-tab" data-tab="privacy">◈ Privacy & Data</button>
  <div class="nav-label">PLATFORM</div>
  <button class="setting-tab" data-tab="integrations">⌘ Integrations</button>
  <button class="setting-tab" data-tab="automation">⇄ Automation</button>
  <button class="setting-tab" data-tab="analytics">▥ Analytics Preferences</button>
  <button class="setting-tab" data-tab="maintenance">⚒ Maintenance</button>
 </nav>

 <div class="settings-content panel">
  <section class="setting-section active" id="tab-general">
   <h3>General preferences</h3>
   <p class="muted">Basic workspace configuration.</p>
   <div class="setting-row"><div><b>Application</b><p>ClaimWise AI</p></div><span class="setting-value">Current</span></div>
   <div class="setting-row"><div><b>Administrator role</b><p>Owner-level administrative access</p></div><span class="setting-value">{{ admin.role }}</span></div>
   <div class="setting-row"><div><b>Language</b><p>Interface display preference</p></div><select id="languagePref" class="form-select setting-select"><option value="en">English</option><option value="hi">Hindi (future interface support)</option></select></div>
   <div class="setting-row"><div><b>Timezone</b><p>Used for local display preferences</p></div><select id="timezonePref" class="form-select setting-select"><option value="Asia/Kolkata">India Standard Time</option><option value="UTC">UTC</option><option value="America/New_York">Eastern Time</option><option value="Europe/London">London</option></select></div>
   <button class="btn btn-cyan mt-3" id="saveGeneral">Save Preferences</button>
  </section>

  <section class="setting-section" id="tab-appearance">
   <h3>Appearance & personalization</h3><p class="muted">Choose how your Owner Console looks.</p>
   <div class="theme-grid">
    <button class="theme-choice" data-theme-choice="dark"><span class="theme-preview preview-dark">◐</span><b>Dark mode</b><small>Dark workspace</small></button>
    <button class="theme-choice" data-theme-choice="light"><span class="theme-preview preview-light">☀</span><b>Light mode</b><small>Bright workspace</small></button>
    <button class="theme-choice" data-theme-choice="system"><span class="theme-preview preview-system">◑</span><b>System default</b><small>Follow device settings</small></button>
   </div>
   <h5 class="mt-4">Accent color</h5>
   <div class="accent-options">
    <button data-accent="cyan" class="accent-dot accent-cyan" aria-label="Cyan"></button>
    <button data-accent="blue" class="accent-dot accent-blue" aria-label="Blue"></button>
    <button data-accent="violet" class="accent-dot accent-violet" aria-label="Violet"></button>
    <button data-accent="green" class="accent-dot accent-green" aria-label="Green"></button>
    <button data-accent="orange" class="accent-dot accent-orange" aria-label="Orange"></button>
   </div>
   <div class="setting-row mt-4"><div><b>Compact layout</b><p>Reduce spacing in the admin interface</p></div><input type="checkbox" id="compactMode" class="form-check-input"></div>
   <div class="setting-row"><div><b>Animations</b><p>Enable interface transitions</p></div><input type="checkbox" id="motionMode" class="form-check-input" checked></div>
  </section>

  <section class="setting-section" id="tab-notifications">
   <h3>Notification preferences</h3><p class="muted">Choose which local dashboard notifications you prefer.</p>
   {% for key,label,desc in [
    ('registration','New registrations','Registration activity'),
    ('login','Login events','Successful and failed login events'),
    ('system','System alerts','Application and database warnings'),
    ('claims','Claim updates','Claim workflow updates when implemented'),
    ('reports','Report reminders','Scheduled report reminders when implemented')
   ] %}
   <div class="setting-row"><div><b>{{ label }}</b><p>{{ desc }}</p></div><input type="checkbox" class="form-check-input notification-pref" data-key="{{ key }}" checked></div>
   {% endfor %}
   <button class="btn btn-cyan mt-3" id="saveNotifications">Save Notification Preferences</button>
   <p class="muted mt-3 small">These preferences are stored in this browser. Email and push delivery require a notification service.</p>
  </section>

  <section class="setting-section" id="tab-profile">
   <h3>Administrator profile</h3><p class="muted">Update your account's display name and email.</p>
   <form method="POST" action="{{ url_for('admin.settings') }}">
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
    <label class="form-label">Administrator name</label>
    <input class="form-control mb-3" name="name" value="{{ admin.name }}" required minlength="2">
    <label class="form-label">Email address</label>
    <input class="form-control mb-3" type="email" name="email" value="{{ admin.email }}" required>
    <label class="form-label">Account role</label>
    <input class="form-control mb-3" value="{{ admin.role }}" disabled>
    <button class="btn btn-cyan">Update Profile</button>
   </form>
  </section>

  <section class="setting-section" id="tab-security">
   <h3>Security center</h3><p class="muted">Security status and recommended protections.</p>
   <div class="security-card"><span class="status-dot"></span><b>Password hashing</b><span class="setting-value">Enabled by application</span></div>
   <div class="security-card"><span class="status-dot"></span><b>Role-based access control</b><span class="setting-value">Enabled</span></div>
   <div class="security-card"><span class="status-dot"></span><b>CSRF protection</b><span class="setting-value">Configured</span></div>
   <div class="security-card"><span class="status-dot"></span><b>HTTP-only session cookie</b><span class="setting-value">Configured</span></div>
   <div class="alert alert-warning mt-3">Before public deployment, enable HTTPS, secure cookies, production secrets, rate limiting and a tested password recovery process. Do not use the Flask development server in production.</div>
   <a class="btn btn-outline-info" href="{{ url_for('admin.activity') }}">Review Activity Logs</a>
  </section>

  <section class="setting-section" id="tab-privacy">
   <h3>Privacy & data controls</h3><p class="muted">Transparency and responsible data handling.</p>
   <div class="setting-row"><div><b>Anonymous visitor analytics</b><p>Visitor IDs are pseudonymous session identifiers, not verified identities.</p></div><span class="setting-value">Configured</span></div>
   <div class="setting-row"><div><b>Analytics disclosure</b><p>Explain analytics collection in your public privacy notice.</p></div><span class="setting-value">Action required</span></div>
   <div class="setting-row"><div><b>Data retention policy</b><p>Define and implement retention periods before production.</p></div><span class="setting-value">Not configured</span></div>
   <div class="setting-row"><div><b>Medical data protection</b><p>Use access controls, encryption and minimum necessary data collection.</p></div><span class="setting-value">Review required</span></div>
  </section>

  <section class="setting-section" id="tab-integrations">
   <h3>Integrations</h3><p class="muted">Prepare external services for future connection.</p>
   <div class="integration-card"><div><b>Google Workspace</b><p>Google Sheets, Drive and OAuth-based integrations.</p><span class="setting-value">Not connected</span></div><span class="integration-icon">G</span></div>
   <div class="integration-card"><div><b>n8n Automation</b><p>Webhook-driven workflows and scheduled automation.</p><span class="setting-value">Not connected</span></div><span class="integration-icon">n8n</span></div>
   <div class="integration-card"><div><b>Email provider</b><p>Transactional email and system notifications.</p><span class="setting-value">Not connected</span></div><span class="integration-icon">✉</span></div>
   <div class="alert alert-info mt-3">Integrations are informational until credentials, backend connectors and connection tests are implemented. Never paste API secrets into this page.</div>
  </section>

  <section class="setting-section" id="tab-automation">
   <h3>Automation center</h3><p class="muted">Plan and monitor future workflow automation.</p>
   <div class="setting-row"><div><b>Registration notification workflow</b><p>Trigger an alert after successful registration.</p></div><span class="setting-value">Not configured</span></div>
   <div class="setting-row"><div><b>Scheduled analytics report</b><p>Generate periodic visitor reports.</p></div><span class="setting-value">Not configured</span></div>
   <div class="setting-row"><div><b>Claim status workflow</b><p>Trigger notifications when claim processing is implemented.</p></div><span class="setting-value">Not configured</span></div>
   <div class="setting-row"><div><b>Failure alerts</b><p>Notify administrators of system errors.</p></div><span class="setting-value">Not configured</span></div>
  </section>

  <section class="setting-section" id="tab-analytics">
   <h3>Analytics preferences</h3><p class="muted">Choose the default reporting period.</p>
   <label class="form-label">Default analytics period</label>
   <select id="analyticsPeriod" class="form-select setting-select"><option value="7">Last 7 days</option><option value="30">Last 30 days</option></select>
   <a id="analyticsLink" class="btn btn-cyan mt-3" href="{{ url_for('admin.analytics') }}">Open Analytics</a>
   <p class="muted small mt-3">Analytics currently reflects recorded application events. It does not represent real-time active sessions.</p>
  </section>

  <section class="setting-section" id="tab-maintenance">
   <h3>Maintenance & operations</h3><p class="muted">Operational information and safe maintenance links.</p>
   <div class="setting-row"><div><b>Application health</b><p>Check database connectivity and basic application status.</p></div><a class="btn btn-outline-info btn-sm" href="{{ url_for('admin.system_health') }}">Check</a></div>
   <div class="setting-row"><div><b>Analytics export</b><p>Download recorded analytics events as CSV.</p></div><a class="btn btn-outline-info btn-sm" href="{{ url_for('admin.export_report') }}">Export</a></div>
   <div class="setting-row"><div><b>Database backup</b><p>Backup and restore automation is not yet configured.</p></div><span class="setting-value">Not configured</span></div>
   <div class="alert alert-warning mt-3">Destructive actions such as database reset, account deletion and maintenance mode will only be added with proper authorization, confirmations and recovery procedures.</div>
  </section>
 </div>
</div>
{% endblock %}
{% block scripts %}
<script>
(function(){
 const tabs=document.querySelectorAll(".setting-tab");
 const sections=document.querySelectorAll(".setting-section");
 tabs.forEach(btn=>btn.addEventListener("click",()=>{
  tabs.forEach(x=>x.classList.remove("active"));
  sections.forEach(x=>x.classList.remove("active"));
  btn.classList.add("active");
  document.getElementById("tab-"+btn.dataset.tab).classList.add("active");
  localStorage.setItem("cw_settings_tab",btn.dataset.tab);
 }));
 const savedTab=localStorage.getItem("cw_settings_tab");
 if(savedTab){const target=document.querySelector('[data-tab="'+savedTab+'"]');if(target)target.click();}
 document.querySelectorAll("[data-theme-choice]").forEach(btn=>btn.addEventListener("click",()=>{
  ClaimWiseSettings.applyTheme(btn.dataset.themeChoice);
 }));
 document.querySelectorAll("[data-accent]").forEach(btn=>btn.addEventListener("click",()=>{
  ClaimWiseSettings.applyAccent(btn.dataset.accent);
 }));
 const compact=document.getElementById("compactMode");
 compact.checked=localStorage.getItem("cw_compact")==="true";
 compact.addEventListener("change",()=>{document.documentElement.classList.toggle("compact",compact.checked);localStorage.setItem("cw_compact",compact.checked)});
 document.documentElement.classList.toggle("compact",compact.checked);
 const motion=document.getElementById("motionMode");
 motion.checked=localStorage.getItem("cw_motion")!=="false";
 motion.addEventListener("change",()=>{localStorage.setItem("cw_motion",motion.checked);document.documentElement.classList.toggle("reduce-motion",!motion.checked)});
 document.querySelectorAll(".notification-pref").forEach(el=>{const saved=localStorage.getItem("cw_notify_"+el.dataset.key);if(saved!==null)el.checked=saved==="true";});
 document.getElementById("saveNotifications").addEventListener("click",()=>{
  document.querySelectorAll(".notification-pref").forEach(el=>localStorage.setItem("cw_notify_"+el.dataset.key,el.checked));
  alert("Notification preferences saved in this browser.");
 });
 const language=document.getElementById("languagePref"),zone=document.getElementById("timezonePref"),period=document.getElementById("analyticsPeriod");
 language.value=localStorage.getItem("cw_language")||"en";
 zone.value=localStorage.getItem("cw_timezone")||"Asia/Kolkata";
 period.value=localStorage.getItem("cw_period")||"7";
 document.getElementById("saveGeneral").addEventListener("click",()=>{
  localStorage.setItem("cw_language",language.value);
  localStorage.setItem("cw_timezone",zone.value);
  localStorage.setItem("cw_period",period.value);
  alert("General preferences saved in this browser.");
 });
 document.getElementById("analyticsLink").href="{{ url_for('admin.analytics') }}?period="+period.value;
 period.addEventListener("change",()=>document.getElementById("analyticsLink").href="{{ url_for('admin.analytics') }}?period="+period.value);
})();
</script>
{% endblock %}
'''
(ROOT / "app/templates/admin/settings.html").write_text(settings_template, encoding="utf-8")
print("UPDATED: settings center")

extra_templates = {
"reports.html": r'''{% extends "admin/layout.html" %}
{% block title %}Reports{% endblock %}{% block heading %}Reports & Data Export{% endblock %}
{% block content %}
<div class="row g-3">
 <div class="col-md-6"><div class="panel h-100"><div class="panel-title">Analytics CSV Export</div><p class="muted">Download up to 10,000 recorded analytics events.</p><a class="btn btn-cyan" href="{{ url_for('admin.export_report') }}">Download CSV</a></div></div>
 <div class="col-md-6"><div class="panel h-100"><div class="panel-title">Visual Analytics</div><p class="muted">Review traffic and registration charts.</p><a class="btn btn-outline-info" href="{{ url_for('admin.analytics') }}">Open Analytics</a></div></div>
</div>
<div class="alert alert-info mt-3">Exports contain application analytics events, not medical claim documents or fabricated claim statistics.</div>
{% endblock %}''',
"system_health.html": r'''{% extends "admin/layout.html" %}
{% block title %}System Health{% endblock %}{% block heading %}System Health Monitor{% endblock %}
{% block content %}
<div class="row g-3">
 {% for label,value in [('Application',application_status),('Database',database_status),('Python',python_version),('Registered records',user_count),('Analytics events',event_count)] %}
 <div class="col-md-6 col-xl-4"><div class="stat"><div class="stat-label">{{ label }}</div><div class="stat-value" style="font-size:22px">{{ value }}</div></div></div>
 {% endfor %}
</div>
<div class="alert alert-warning mt-4">This is a basic application and database health check. CPU, RAM, disk monitoring and production uptime monitoring are not configured.</div>
{% endblock %}''',
"activity.html": r'''{% extends "admin/layout.html" %}
{% block title %}Activity Logs{% endblock %}{% block heading %}Application Activity Logs{% endblock %}
{% block content %}
<div class="panel"><div class="panel-title">Recent recorded events</div><p class="muted">These are visitor and application analytics events, not a complete administrator audit trail.</p>
<div class="table-responsive"><table class="table"><thead><tr><th>Event</th><th>Visitor reference</th><th>Path</th><th>Time</th></tr></thead><tbody>
{% for event in events %}<tr><td>{{ event.event_type }}</td><td>{{ event.visitor_id[:12] if event.visitor_id else '—' }}…</td><td>{{ event.path or '—' }}</td><td>{{ event.created_at }}</td></tr>
{% else %}<tr><td colspan="4">No events recorded yet.</td></tr>{% endfor %}
</tbody></table></div></div>
{% endblock %}'''
}

for filename, content in extra_templates.items():
    (ROOT / "app/templates/admin" / filename).write_text(content, encoding="utf-8")
    print("CREATED:", filename)

css_path = ROOT / "app/static/css/admin.css"
css = css_path.read_text(encoding="utf-8")
css += r'''

/* Enterprise settings center and theme system */
.theme-toggle{background:#172432;border:1px solid var(--border);color:var(--cyan);padding:9px 13px;border-radius:10px;font-weight:700;font-size:12px}
.settings-shell{display:grid;grid-template-columns:235px minmax(0,1fr);gap:18px;align-items:start}
.settings-nav{padding:13px;position:sticky;top:15px}
.setting-tab{width:100%;display:block;text-align:left;background:transparent;border:0;color:#a9b7c8;padding:11px 12px;border-radius:9px;font-size:13px;margin:3px 0}
.setting-tab:hover,.setting-tab.active{background:rgba(0,229,212,.12);color:var(--cyan)}
.settings-content{min-height:570px}
.setting-section{display:none}
.setting-section.active{display:block}
.setting-section h3{font-size:20px;font-weight:800;margin-bottom:7px}
.setting-row{display:flex;align-items:center;justify-content:space-between;gap:15px;padding:16px 0;border-bottom:1px solid var(--line)}
.setting-row p,.integration-card p{margin:4px 0 0;color:var(--muted);font-size:12px}
.setting-value{font-size:11px;color:var(--cyan);border:1px solid var(--line);border-radius:20px;padding:5px 10px;white-space:nowrap}
.setting-select{max-width:210px}
.theme-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:18px}
.theme-choice{background:#111d2a;border:1px solid #314256;border-radius:13px;padding:12px;color:#edf5ff;display:flex;flex-direction:column;gap:6px;text-align:left}
.theme-choice:hover{border-color:var(--cyan)}
.theme-preview{height:65px;border-radius:8px;display:grid;place-items:center;font-size:28px}
.preview-dark{background:#07090e;color:#00e5d4}.preview-light{background:#f2f5fa;color:#25344a}.preview-system{background:linear-gradient(90deg,#07090e 50%,#f2f5fa 50%);color:#00e5d4}
.theme-choice small{color:var(--muted)}
.accent-options{display:flex;gap:13px;margin-top:14px}
.accent-dot{width:30px;height:30px;border-radius:50%;border:3px solid #ffffff22}
.accent-cyan{background:#00e5d4}.accent-blue{background:#399bff}.accent-violet{background:#a78bfa}.accent-green{background:#34d399}.accent-orange{background:#fb923c}
.security-card,.integration-card{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:15px;border:1px solid var(--line);border-radius:12px;margin:10px 0}
.integration-card p{margin-bottom:7px}
.integration-icon{font-size:23px;font-weight:900;color:var(--cyan);padding:10px}
.compact .panel,.compact .stat{padding:13px}
.reduce-motion *{transition:none!important;animation:none!important;scroll-behavior:auto!important}

/* Light appearance overrides */
html[data-theme="light"]{color-scheme:light}
html[data-theme="light"] body{background:#f3f6fb!important;color:#172338!important}
html[data-theme="light"] .sidebar{background:#ffffff!important;border-color:#dce4ee!important}
html[data-theme="light"] .main{background:#f3f6fb!important}
html[data-theme="light"] .panel,html[data-theme="light"] .stat{background:#ffffff!important;border-color:#dce4ee!important;color:#172338!important;box-shadow:0 8px 28px #1b35500c}
html[data-theme="light"] .page-title,html[data-theme="light"] .panel-title,html[data-theme="light"] .stat-value,html[data-theme="light"] h2,html[data-theme="light"] h3,html[data-theme="light"] h5{color:#172338!important}
html[data-theme="light"] .sidebar a{color:#526176}
html[data-theme="light"] .sidebar a:hover,html[data-theme="light"] .sidebar a.active{color:#075b63;background:#e8f8f7}
html[data-theme="light"] .brand{color:#172338}
html[data-theme="light"] .admin-chip{background:#fff;color:#087f78}
html[data-theme="light"] .muted,html[data-theme="light"] .panel-sub,html[data-theme="light"] .stat-label{color:#65748a!important}
html[data-theme="light"] .table{--bs-table-color:#25344a;--bs-table-border-color:#e1e7ef}
html[data-theme="light"] .table th{color:#087f78}
html[data-theme="light"] .table tbody tr:hover td{background:#f0f8fa}
html[data-theme="light"] .form-control,html[data-theme="light"] .form-select{background:#fff!important;color:#172338!important;border-color:#d5deea!important}
html[data-theme="light"] .setting-tab{color:#526176}
html[data-theme="light"] .setting-tab.active,html[data-theme="light"] .setting-tab:hover{background:#e8f8f7;color:#087f78}
html[data-theme="light"] .theme-choice{background:#f7f9fc;color:#172338;border-color:#dce4ee}
html[data-theme="light"] .security-card,html[data-theme="light"] .integration-card{border-color:#dce4ee}
html[data-theme="light"] .theme-toggle{background:#fff;color:#087f78}
html[data-theme="light"] .nav-label{color:#8492a5}
@media(max-width:900px){.settings-shell{grid-template-columns:1fr}.settings-nav{position:static;display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}.settings-nav .nav-label{grid-column:1/-1}.theme-grid{grid-template-columns:1fr}}
'''
css_path.write_text(css, encoding="utf-8")
print("UPDATED: admin stylesheet")

print("\nCHECKING PYTHON FILES...")
if not compileall.compile_dir(str(ROOT / "app"), quiet=1):
    raise RuntimeError("Python compilation failed.")

print("PYTHON COMPILE: OK")

print("\nCHECKING FLASK ROUTES AND TEMPLATE RENDERING...")
import sys
sys.path.insert(0, str(ROOT))
from app import create_app
from app.models.user import User

app = create_app()
app.config["TESTING"] = True

expected = [
    "admin.settings",
    "admin.reports",
    "admin.export_report",
    "admin.system_health",
    "admin.activity"
]

for endpoint in expected:
    if endpoint not in app.view_functions:
        raise RuntimeError(f"Missing endpoint: {endpoint}")

with app.test_client() as client:
    response = client.get("/admin/login")
    if response.status_code != 200:
        raise RuntimeError(f"Admin login page failed: {response.status_code}")

    with app.app_context():
        admin = User.query.filter_by(role="ADMIN").first()
        admin_id = admin.id if admin else None

    if admin_id is None:
        raise RuntimeError("No ADMIN account found. Existing account was not changed.")

    with client.session_transaction() as sess:
        sess["_user_id"] = str(admin_id)
        sess["_fresh"] = True

    for path in [
        "/admin/settings",
        "/admin/reports",
        "/admin/system-health",
        "/admin/activity",
        "/admin/analytics",
        "/admin/dashboard"
    ]:
        result = client.get(path)
        if result.status_code != 200:
            raise RuntimeError(f"Page test failed: {path} -> {result.status_code}")
        print("PAGE OK:", path)

print("\nENTERPRISE SETTINGS UPGRADE: SUCCESS")
print("BACKUP:", backup)

