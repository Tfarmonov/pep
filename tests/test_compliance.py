from app import compliance as C
from tests.conftest import REGISTRATION


def test_marketing_copy_blocks_human_use_language():
    terms = {h["term"].lower() for h in C.check_marketing_copy("Recommended dosage before injection for fat loss")}
    assert {"dosage", "injection", "fat loss"} <= terms


def test_marketing_copy_blocks_warning_letter_products():
    hits = C.check_marketing_copy("Semaglutide 5 mg vial")
    assert any("FDA" in h["reason"] for h in hits)


def test_marketing_copy_allows_research_description():
    assert C.check_marketing_copy("Neuropeptide used as a reference standard in receptor binding assays.") == []


def test_registration_valid():
    assert C.validate_registration(dict(REGISTRATION)) == []


def test_registration_rejects_po_box_short_description_and_missing_attestation():
    f = {**REGISTRATION, "address_line1": "P.O. Box 123", "research_description": "research", "attest": ""}
    errors = " ".join(C.validate_registration(f))
    assert "PO box" in errors and "40 characters" in errors and "attestation" in errors


def test_registration_rejects_short_or_mismatched_password():
    errors = C.validate_registration({**REGISTRATION, "password": "short", "password_confirm": "other"})
    assert any("12 characters" in e for e in errors) and any("do not match" in e for e in errors)


def test_free_email_detection():
    assert C.is_free_email("someone@Gmail.com")
    assert not C.is_free_email("someone@mit.edu")


def test_order_flags():
    flags = C.order_flags(prior_orders=0, orders_last_7_days=3, free_email=True, items=[{"qty": 6, "max": 5}])
    assert flags == ["first_order", "free_email_domain", "high_order_frequency", "quantity_over_limit"]
    assert C.order_flags(5, 1, False, [{"qty": 1, "max": 5}]) == []
