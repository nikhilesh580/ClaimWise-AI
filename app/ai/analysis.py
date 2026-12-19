from datetime import date


def analyze_claim_details(claim):
    """
    Explainable administrative completeness indicators only.
    Does not determine fraud, medical necessity, policy eligibility,
    or whether a claim should be approved or rejected.
    """
    findings = []

    policy = (claim.policy_number or "").strip()
    provider = (claim.provider_name or "").strip()
    description = (claim.description or "").strip()
    amount = claim.claimed_amount

    if not policy:
        findings.append("Policy number is missing.")

    if not provider:
        findings.append("Hospital or provider name is missing.")

    if len(description) < 30:
        findings.append(
            "Claim description is short; additional details may be needed."
        )

    if amount is None or amount <= 0:
        findings.append("Claimed amount must be greater than zero.")

    if claim.admission_date and claim.admission_date > date.today():
        findings.append(
            "Admission date is in the future; verify the entered date."
        )

    if claim.discharge_date and claim.admission_date:
        if claim.discharge_date < claim.admission_date:
            findings.append(
                "Discharge date is earlier than admission date."
            )

    if not claim.discharge_date:
        findings.append(
            "Discharge date is not provided; verify whether it is required."
        )

    documents = list(getattr(claim, "documents", []) or [])
    if not documents:
        findings.append(
            "No supporting document is attached; verify documentation requirements."
        )

    return {
        "review_level": (
            "Additional verification suggested"
            if findings else "Basic completeness checks passed"
        ),
        "findings": findings,
        "document_count": len(documents)
    }


def analyze_claim(claim):
    details = analyze_claim_details(claim)
    findings = details["findings"]

    if findings:
        return (
            "Additional information or verification may be needed."
            "\n\nPreliminary findings:\n- "
            + "\n- ".join(findings)
            + "\n\nThis is not an approval, fraud, or eligibility decision."
        )

    return (
        "Basic submitted fields passed preliminary completeness checks."
        "\n\nNo basic completeness issues were detected. "
        "This is not an approval or eligibility decision."
    )
