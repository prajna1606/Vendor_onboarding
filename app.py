from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional
from uuid import uuid4

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from grok_client import grok_semantic_review
from rules import check_documents, check_payee_and_bank, check_tax_id

app = FastAPI(title="Vendor Onboarding Automator (PS-2)")

RUN_HISTORY: list[dict] = []
TEMPLATE_PATH = Path(__file__).parent / "templates" / "index.html"


class VendorSubmission(BaseModel):
    vendor_name: str = Field(..., min_length=2)
    country: Literal["IN", "US"] = "IN"
    tax_id: str = Field(..., min_length=1)
    bank_account_holder: str = Field(..., min_length=2)
    bank_country: Literal["IN", "US"] = "IN"
    has_tax_certificate: bool = True
    has_bank_proof: bool = True
    notes: Optional[str] = ""


@app.post("/api/onboard")
def onboard_vendor(sub: VendorSubmission) -> dict:
    doc_res = check_documents(sub.has_tax_certificate, sub.has_bank_proof)
    tax_res = check_tax_id(sub.country, sub.tax_id)
    payee_res = check_payee_and_bank(
        sub.vendor_name,
        sub.bank_account_holder,
        sub.country,
        sub.bank_country,
    )

    stages = [doc_res["stage"], tax_res["stage"], payee_res["stage"]]
    review = grok_semantic_review(sub.model_dump(), stages)

    missing_docs = doc_res["missing_docs"]
    tax_ok = tax_res["tax_ok"]
    tax_hint = tax_res["tax_hint"]
    name_match = payee_res["name_match"]
    bank_country_match = payee_res["bank_country_match"]
    payee_reasons = payee_res["reasons"]

    if not name_match:
        decision: Literal["APPROVED", "PENDING", "REJECTED"] = "REJECTED"
        reasoning = (
            f"Rejected due to payee mismatch: {' '.join(payee_reasons)} "
            f"{review['risk_notes']}"
        ).strip()
    elif missing_docs or not tax_ok or not bank_country_match:
        decision = "PENDING"
        pending_items = (
            missing_docs
            + ([] if tax_ok else [tax_hint])
            + ([] if bank_country_match else [f"Align bank country with {sub.country}"])
        )
        reasoning = (
            f"Held for follow-up ({'; '.join(pending_items)}). "
            f"{review['risk_notes']}"
        ).strip()
    else:
        decision = "APPROVED"
        reasoning = f"All checks passed for {sub.vendor_name}. {review['risk_notes']}".strip()

    stages.append({
        "stage": "4. Decision & Follow-Up Synthesis",
        "status": (
            "pass"
            if decision == "APPROVED"
            else ("warn" if decision == "PENDING" else "fail")
        ),
        "detail": f"Final Status: {decision} (Grok used: {review['used_grok']})",
    })

    record = {
        "id": str(uuid4())[:8],
        "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
        "vendor_name": sub.vendor_name,
        "decision": decision,
        "reasoning": reasoning,
        "followup_message": (
            "None required." if decision == "APPROVED" else review["followup_message"]
        ),
        "stages": stages,
    }
    RUN_HISTORY.insert(0, record)
    return record


@app.get("/api/runs")
def get_runs() -> list[dict]:
    return RUN_HISTORY


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return TEMPLATE_PATH.read_text(encoding="utf-8")