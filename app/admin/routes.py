from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, send_from_directory, current_app
import csv
import io
from sqlalchemy import text
from flask_login import current_user, login_user, logout_user
from sqlalchemy import func, distinct
from app.extensions import db
from app.models.user import User
from app.models.analytics import AnalyticsEvent
from app.models.claim import Claim
from app.ai.analysis import analyze_claim_details
from app.models.claim_document import ClaimDocument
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
    search = request.args.get("q", "").strip()
    query = Claim.query.join(User, Claim.user_id == User.id)

    if search:
        query = query.filter(db.or_(
            Claim.claim_ref.ilike(f"%{search}%"),
            User.name.ilike(f"%{search}%"),
            User.email.ilike(f"%{search}%")
        ))

    claim_list = query.order_by(Claim.created_at.desc()).limit(300).all()

    claim_insights = {
        claim.id: analyze_claim_details(claim)
        for claim in claim_list
    }

    return render_template(
        "admin/claims.html",
        claims=claim_list,
        claim_insights=claim_insights,
        search=search,
        total_claims=Claim.query.count(),
        submitted=Claim.query.filter_by(status="Submitted").count(),
        under_review=Claim.query.filter_by(status="Under Review").count(),
        decided=Claim.query.filter(Claim.status.in_(["Approved", "Rejected"])).count()
    )


@admin_bp.route("/claims/<int:claim_id>/review", methods=["POST"])
@admin_required
def update_claim(claim_id):
    claim = db.session.get(Claim, claim_id)
    if claim is None:
        flash("Claim not found.", "danger")
        return redirect(url_for("admin.claims"))

    status = request.form.get("status", "")
    note = request.form.get("admin_note", "").strip()

    if status not in ("Submitted", "Under Review", "Approved", "Rejected"):
        flash("Invalid claim status.", "danger")
    elif len(note) > 2000:
        flash("Reviewer note is too long.", "danger")
    else:
        try:
            claim.status = status
            claim.admin_note = note
            db.session.commit()
            flash(f"Claim {claim.claim_ref} updated.", "success")
        except Exception:
            db.session.rollback()
            current_app.logger.exception("Claim review update failed.")
            flash("Claim update failed. Please try again.", "danger")

    return redirect(url_for("admin.claims"))


@admin_bp.route("/settings", methods=["GET", "POST"])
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



@admin_bp.route("/claims/analytics")
@admin_required
def claim_analytics():
    total_claims = Claim.query.count()
    total_amount = db.session.query(
        func.coalesce(func.sum(Claim.claimed_amount), 0)
    ).scalar() or 0
    average_amount = (
        float(total_amount) / total_claims if total_claims else 0
    )

    status_rows = db.session.query(
        Claim.status, func.count(Claim.id)
    ).group_by(Claim.status).all()

    type_rows = db.session.query(
        Claim.claim_type, func.count(Claim.id)
    ).group_by(Claim.claim_type).all()

    status_labels = [str(row[0] or "Unknown") for row in status_rows]
    status_values = [int(row[1]) for row in status_rows]
    type_labels = [str(row[0] or "Unknown") for row in type_rows]
    type_values = [int(row[1]) for row in type_rows]

    approved_count = sum(
        count for status, count in status_rows
        if str(status).lower() == "approved"
    )
    rejected_count = sum(
        count for status, count in status_rows
        if str(status).lower() == "rejected"
    )
    pending_count = sum(
        count for status, count in status_rows
        if str(status).lower() in ("submitted", "under review")
    )

    return render_template(
        "admin/claim_analytics.html",
        total_claims=total_claims,
        total_amount=float(total_amount),
        average_amount=average_amount,
        approved_count=approved_count,
        rejected_count=rejected_count,
        pending_count=pending_count,
        status_labels=status_labels,
        status_values=status_values,
        type_labels=type_labels,
        type_values=type_values,
    )


@admin_bp.route("/claims/export.csv")
@admin_required
def export_claims_report():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Claim Reference", "User ID", "Policy Number", "Claim Type",
        "Provider", "Claimed Amount", "Status", "Submitted At", "Updated At"
    ])

    claims_data = Claim.query.order_by(
        Claim.created_at.desc()
    ).limit(10000).all()

    for claim in claims_data:
        writer.writerow([
            claim.claim_ref,
            claim.user_id,
            claim.policy_number,
            claim.claim_type,
            claim.provider_name,
            claim.claimed_amount,
            claim.status,
            claim.created_at,
            claim.updated_at,
        ])

    data = io.BytesIO(output.getvalue().encode("utf-8-sig"))
    data.seek(0)

    return send_file(
        data,
        mimetype="text/csv",
        as_attachment=True,
        download_name="claimwise_claim_report.csv",
    )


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


@admin_bp.route("/logout", methods=["POST"])
@admin_required
def logout():
    logout_user()
    flash("Admin logged out successfully.", "success")
    return redirect(url_for("admin.login"))


@admin_bp.route("/claims/documents/<int:document_id>")
@admin_required
def download_claim_document(document_id):
    document = db.session.get(ClaimDocument, document_id)

    if document is None:
        from flask import abort
        abort(404)

    upload_dir = Path(current_app.instance_path) / "claim_documents"

    return send_from_directory(
        upload_dir,
        document.stored_filename,
        as_attachment=True,
        download_name=document.original_filename
    )

