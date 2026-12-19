from app.models.claim import Claim


def test_claim_reference_has_expected_format():
    reference = Claim.generate_reference()

    assert reference.startswith("CW-")
    assert len(reference) == 15
    assert reference[3:].isalnum()


def test_claim_references_are_unique():
    references = {Claim.generate_reference() for _ in range(100)}

    assert len(references) == 100
