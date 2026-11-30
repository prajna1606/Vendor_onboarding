import re


def normalize_name(name: str) -> str:
    cleaned = re.sub(
        r"\b(pvt|private|ltd|limited|inc|llc|corp|co)\b", "", name.lower()
    )
    return re.sub(r"[^a-z0-9]", "", cleaned)


def check_documents(has_tax_certificate: bool, has_bank_proof: bool) -> dict:
    missing_docs = []
    if not has_tax_certificate:
        missing_docs.append("Tax registration certificate")
    if not has_bank_proof:
        missing_docs.append("Cancelled cheque / bank account proof")

    return {
        "missing_docs": missing_docs,
        "stage": {
            "stage": "1. Document & Completeness Check",
            "status": "pass" if not missing_docs else "warn",
            "detail": (
                "All required compliance documents present."
                if not missing_docs
                else f"Missing: {', '.join(missing_docs)}."
            ),
        },
    }


def check_tax_id(country: str, tax_id: str) -> dict:
    tid = tax_id.strip().upper()
    if country == "IN":
        ok = bool(
            re.fullmatch(
                r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]", tid
            )
            or re.fullmatch(r"[A-Z]{5}[0-9]{4}[A-Z]", tid)
        )
        hint = "Expected valid Indian PAN (10 chars) or GSTIN (15 chars)."
    else:
        ok = bool(re.fullmatch(r"\d{2}-\d{7}", tid) or re.fullmatch(r"\d{9}", tid))
        hint = "Expected valid US EIN (XX-XXXXXXX or 9 digits)."

    return {
        "tax_ok": ok,
        "tax_hint": hint,
        "stage": {
            "stage": "2. Tax ID & Jurisdiction Check",
            "status": "pass" if ok else "warn",
            "detail": (
                f"Tax ID {tax_id} matches {country} format."
                if ok
                else f"Invalid Tax ID '{tax_id}' for {country}. {hint}"
            ),
        },
    }


def check_payee_and_bank(
    vendor_name: str,
    bank_account_holder: str,
    country: str,
    bank_country: str,
) -> dict:
    vendor_norm = normalize_name(vendor_name)
    holder_norm = normalize_name(bank_account_holder)
    name_match = bool(
        vendor_norm
        and holder_norm
        and (
            vendor_norm == holder_norm
            or vendor_norm in holder_norm
            or holder_norm in vendor_norm
        )
    )
    bank_country_match = country == bank_country
    payee_ok = name_match and bank_country_match

    reasons = []
    if not name_match:
        reasons.append(
            f"Vendor '{vendor_name}' does not match bank holder '{bank_account_holder}'."
        )
    if not bank_country_match:
        reasons.append(
            f"Bank country ({bank_country}) differs from vendor country ({country})."
        )

    return {
        "name_match": name_match,
        "bank_country_match": bank_country_match,
        "reasons": reasons,
        "stage": {
            "stage": "3. Bank & Payee Consistency",
            "status": "pass" if payee_ok else "fail",
            "detail": (
                "Vendor name and bank details align."
                if payee_ok
                else " ".join(reasons)
            ),
        },
    }