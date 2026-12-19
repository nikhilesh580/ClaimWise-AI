from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, current_app, send_from_directory, abort
)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models.claim import Claim
from app.models.claim_document import ClaimDocument
from app.ai.analysis import analyze_claim

user_bp = Blueprint("user", __name__)

ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}
MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_FILES = 5


def validate_documents(files):
    selected = [f for f in files if f and f.filename]

    if len(selected) > MAX_FILES:
        return None, "You can upload a maximum of 5 documents."

    validated = []

    for file in selected:
        original = secure_filename(file.filename)

        if not original or "." not in original:
            return None, "Invalid document filename."

        extension = original.rsplit(".", 1)[1].lower()

        if extension not in ALLOWED_EXTENSIONS:
            return None, "Only PDF, JPG, JPEG and PNG files are allowed."

        data = file.read(MAX_FILE_SIZE + 1)
        file.seek(0)

        if not data:
            return None, "Empty documents cannot be uploaded."

        if len(data) > MAX_FILE_SIZE:
            return None, "Each document must be 10 MB or smaller."

        validated.append((file, original, extension, len(data)))

    return validated, None


@user_bp.route("/dashboard")
@login_required
def dashboard():
    claim_count = Claim.query.filter_by(user_id=current_user.id).count()
    return render_template(
        "user/dashboard.html",
        user=current_user,
        claim_count=claim_count
    )


@user_bp.route("/claims/new", methods=["GET", "POST"])
@login_required
def new_claim():
    if request.method == "POST":
        policy_number = request.form.get("policy_number", "").strip()
        claim_type = request.form.get("claim_type", "").strip()
        provider_name = request.form.get("provider_name", "").strip()
        description = request.form.get("description", "").strip()

        try:
            admission_date = date.fromisoformat(
                request.form.get("admission_date", "")
            )
            discharge_raw = request.form.get("discharge_date", "").strip()
            discharge_date = (
                date.fromisoformat(discharge_raw) if discharge_raw else None
            )
            amount = Decimal(request.form.get("claimed_amount", "0"))
        except (ValueError, InvalidOperation):
            flash("Please enter valid dates and claim amount.", "danger")
            return render_template("user/new_claim.html")

        documents, document_error = validate_documents(
            request.files.getlist("documents")
        )

        if document_error:
            flash(document_error, "danger")
        elif not all([policy_number, claim_type, provider_name, description]):
            flash("Please complete all required fields.", "danger")
        elif len(policy_number) > 80 or len(provider_name) > 150:
            flash("One or more fields exceed the allowed length.", "danger")
        elif claim_type not in (
            "Hospitalization", "Day Care",
            "Pre/Post Hospitalization", "Other"
        ):
            flash("Please select a valid claim type.", "danger")
        elif amount <= 0 or amount > Decimal("9999999999.99"):
            flash("Enter a valid positive claim amount.", "danger")
        elif admission_date > date.today():
            flash("Admission date cannot be in the future.", "danger")
        elif discharge_date and discharge_date < admission_date:
            flash("Discharge date cannot be earlier than admission date.", "danger")
        elif discharge_date and discharge_date > date.today():
            flash("Discharge date cannot be in the future.", "danger")
        elif len(description) < 20 or len(description) > 5000:
            flash("Description must contain 20 to 5000 characters.", "danger")
        else:
            claim = Claim(
                claim_ref=Claim.generate_reference(),
                user_id=current_user.id,
                policy_number=policy_number,
                claim_type=claim_type,
                provider_name=provider_name,
                admission_date=admission_date,
                discharge_date=discharge_date,
                claimed_amount=amount,
                description=description,
                status="Submitted"
            )

            saved_paths = []

            try:
                db.session.add(claim)
                db.session.flush()

                upload_dir = Path(current_app.instance_path) / "claim_documents"
                upload_dir.mkdir(parents=True, exist_ok=True)

                for file, original, extension, size in documents:
                    stored_name = f"{uuid4().hex}.{extension}"
                    destination = upload_dir / stored_name

                    file.save(destination)
                    saved_paths.append(destination)

                    record = ClaimDocument(
                        claim_id=claim.id,
                        original_filename=original,
                        stored_filename=stored_name,
                        file_extension=extension,
                        file_size=size
                    )
                    db.session.add(record)

                db.session.flush()
                claim.ai_summary = analyze_claim(claim)

                db.session.commit()
                flash(
                    f"Claim {claim.claim_ref} submitted successfully.",
                    "success"
                )
                return redirect(url_for("user.my_claims"))

            except Exception:
                db.session.rollback()

                for saved_path in saved_paths:
                    saved_path.unlink(missing_ok=True)

                current_app.logger.exception("Claim submission failed.")
                flash("Claim could not be saved. Please try again.", "danger")

    return render_template("user/new_claim.html")


@user_bp.route("/claims")
@login_required
def my_claims():
    claims = Claim.query.filter_by(
        user_id=current_user.id
    ).order_by(Claim.created_at.desc()).all()

    return render_template("user/my_claims.html", claims=claims)


@user_bp.route("/claims/documents/<int:document_id>")
@login_required
def download_document(document_id):
    document = db.session.get(ClaimDocument, document_id)

    if document is None:
        abort(404)

    if document.claim.user_id != current_user.id:
        abort(403)

    upload_dir = Path(current_app.instance_path) / "claim_documents"

    return send_from_directory(
        upload_dir,
        document.stored_filename,
        as_attachment=True,
        download_name=document.original_filename
    )
