"""Compliance rules derived from docs/compliance-plan.md.

These are business controls, not legal advice. Have counsel review every list below.
"""
import re
from datetime import date

ATTESTATION_VERSION = "2026-12-16"

ATTESTATION_TEXT = [
    "All products will be used only for in vitro or non-clinical laboratory research by qualified personnel.",
    "No product will be used in or on humans or animals, as a drug, food, cosmetic or dietary supplement, "
    "or for diagnostic purposes.",
    "No product will be resold or transferred to any individual or to any party that is not a verified "
    "research organization.",
    "Our organization will handle, store and dispose of products under its own laboratory safety procedures.",
    "We understand that orders may be reviewed, delayed or cancelled, and accounts suspended, if these terms "
    "are not followed.",
]

# Marketing-copy terms that point to human use. Product copy containing these is blocked.
PROHIBITED_TERMS = [
    (r"\bdos(e|es|age|ages|ing)\b", "Dosing language implies human use"),
    (r"\bcycl(e|es|ing)\b", "Cycle language implies human use"),
    (r"\binject(ion|ions|able|ing|ed)?\b", "Injection language implies human use"),
    (r"\b(subcutaneous|intramuscular|sub-q|subq)\b", "Route of administration implies human use"),
    (r"\bbacteriostatic water\b", "Injection supplies imply human use"),
    (r"\bsyringes?\b", "Injection supplies imply human use"),
    (r"\b(weight|fat) loss\b", "Health/weight claim"),
    (r"\banti-?aging\b", "Health claim"),
    (r"\b(heal|healing|recovery|repair)\b", "Therapeutic claim"),
    (r"\b(muscle growth|bodybuilding|performance enhanc\w*)\b", "Performance claim"),
    (r"\b(libido|tanning|skin care|hair growth)\b", "Consumer-use claim"),
    (r"\b(testimonial|before and after|results guaranteed)\b", "Consumer-effect claim"),
    (r"\b(treat|treats|treatment|cure|cures|prevent|prevents)\b", "Disease claim"),
]
_PROHIBITED = [(re.compile(p, re.I), reason) for p, reason in PROHIBITED_TERMS]

# Products named in FDA's 2026 warning letters (MEDIUM confidence). Blocked from the catalog.
HIGH_RISK_PRODUCTS = re.compile(
    r"\b(semaglutide|tirzepatide|retatrutide|tesamorelin|elamipretide|bremelanotide|cagrilintide)\b", re.I
)

FREE_EMAIL_DOMAINS = frozenset({
    "gmail.com", "googlemail.com", "yahoo.com", "ymail.com", "hotmail.com", "outlook.com", "live.com",
    "msn.com", "icloud.com", "me.com", "aol.com", "proton.me", "protonmail.com", "gmx.com", "mail.com",
    "yandex.com", "zoho.com",
})

PO_BOX = re.compile(r"\b(p\.?\s*o\.?\s*box|post\s+office\s+box)\b", re.I)
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

ORG_TYPES = {
    "university": "University or college",
    "cro": "Contract research organization (CRO)",
    "biotech": "Biotech or pharmaceutical company",
    "government": "Government or nonprofit research institute",
    "hospital_research": "Hospital research department (non-clinical lab)",
}

FLAG_LABELS = {
    "first_order": "First order from this organization",
    "free_email_domain": "Account uses a free email domain",
    "high_order_frequency": "3 or more orders in the last 7 days",
    "quantity_over_limit": "Quantity over per-order limit",
}


def check_marketing_copy(*texts: str) -> list[dict]:
    """Return a list of {term, reason} for every prohibited term found."""
    text = "\n".join(t for t in texts if t)
    hits = []
    for rx, reason in _PROHIBITED:
        m = rx.search(text)
        if m:
            hits.append({"term": m.group(0), "reason": reason})
    m = HIGH_RISK_PRODUCTS.search(text)
    if m:
        hits.append({"term": m.group(0), "reason": "Named in FDA 2026 warning letters; not allowed in catalog"})
    return hits


def email_domain(email: str) -> str:
    parts = (email or "").strip().lower().split("@")
    return parts[1] if len(parts) == 2 else ""


def is_free_email(email: str) -> bool:
    return email_domain(email) in FREE_EMAIL_DOMAINS


REQUIRED_REG_FIELDS = {
    "full_name": "Your name", "email": "Work email", "password": "Password", "org_name": "Organization name",
    "org_type": "Organization type", "tax_id": "Tax ID / EIN", "address_line1": "Address", "city": "City",
    "state": "State", "postal_code": "Postal code", "pi_name": "Principal investigator or lab manager",
    "pi_email": "PI or lab manager email", "research_description": "Research description",
}


def validate_registration(f: dict) -> list[str]:
    errors = [f"{label} is required." for key, label in REQUIRED_REG_FIELDS.items() if not f.get(key, "").strip()]
    if f.get("email") and not EMAIL_RE.match(f["email"]):
        errors.append("Enter a valid work email.")
    if f.get("pi_email") and not EMAIL_RE.match(f["pi_email"]):
        errors.append("Enter a valid PI email.")
    if f.get("password") and len(f["password"]) < 12:
        errors.append("Password must be at least 12 characters.")
    if f.get("password") and f.get("password") != f.get("password_confirm"):
        errors.append("Passwords do not match.")
    if f.get("org_type") and f["org_type"] not in ORG_TYPES:
        errors.append("Choose an organization type.")
    if PO_BOX.search(f"{f.get('address_line1', '')} {f.get('address_line2', '')}"):
        errors.append("Shipping must go to a physical institutional address, not a PO box.")
    if f.get("research_description") and len(f["research_description"].strip()) < 40:
        errors.append("Describe the research use in at least 40 characters.")
    born, error = parse_birthday(f.get("birth_month", ""), f.get("birth_day", ""), f.get("birth_year", ""))
    if error:
        errors.append(error)
    elif not is_of_age(born):
        errors.append(f"You must be {MIN_AGE} or older to open an account.")
    if f.get("attest") != "yes":
        errors.append("You must accept the research-use attestation.")
    return errors


def order_flags(prior_orders: int, orders_last_7_days: int, free_email: bool, items: list[dict]) -> list[str]:
    """Flags tell the admin reviewer what to look at. Every order is reviewed before shipping."""
    flags = []
    if prior_orders == 0:
        flags.append("first_order")
    if free_email:
        flags.append("free_email_domain")
    if orders_last_7_days >= 3:
        flags.append("high_order_frequency")
    if any(i["qty"] > i["max"] for i in items):
        flags.append("quantity_over_limit")
    return flags


# ---- Age verification --------------------------------------------------------
MIN_AGE = 21


def age_on(born: date, today: date) -> int:
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def parse_birthday(month: str, day: str, year: str, today: date | None = None) -> tuple[date | None, str | None]:
    """Return (date, None) for a valid, plausible birthday, else (None, error message)."""
    today = today or date.today()
    try:
        born = date(int(year), int(month), int(day))
    except (TypeError, ValueError):
        return None, "Enter a real date of birth (month, day and four-digit year)."
    if born > today or born.year < today.year - 120:
        return None, "Enter a real date of birth (month, day and four-digit year)."
    return born, None


def is_of_age(born: date, today: date | None = None) -> bool:
    return age_on(born, today or date.today()) >= MIN_AGE
