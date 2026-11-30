# Vendor Onboarding Automator (PS-2)

An automated vendor onboarding workflow that validates compliance documents, tax registration IDs, and bank-to-payee consistency. It combines deterministic guardrails with Grok API semantic risk review and automated vendor follow-up drafting.

## How It Works

Each submission runs through four visible stages:

1. **Document & Completeness Check (`rules.py`)** - Verifies required compliance attachments (tax registration certificate and bank account proof).
2. **Tax ID & Jurisdiction Check (`rules.py`)** - Validates tax ID format against the vendor's registered country (`IN` GSTIN/PAN or `US` EIN).
3. **Bank & Payee Consistency (`rules.py`)** - Normalizes entity suffixes (`Pvt Ltd`, `Private Limited`, `Inc`, etc.) to prevent false rejections while catching payee name mismatches and cross-border bank discrepancies.
4. **Decision & Follow-Up Synthesis (`grok_client.py` + `app.py`)** - Uses Grok (`grok-4.7`) to generate a cross-field risk note and an actionable vendor follow-up message whenever a submission is held or rejected, with a deterministic fallback if the API is unavailable.

### Decision Logic
- **`APPROVED`**: All documents present, valid tax ID format, matching payee name, and aligned bank jurisdiction.
- **`PENDING`**: Missing compliance documents, invalid tax ID format, or cross-border bank country mismatch. Triggers a targeted follow-up draft.
- **`REJECTED`**: Bank account holder name does not match the legal vendor entity (high payment-fraud risk).

## Project Structure

```text
Vendor_onboarding/
├── app.py              # FastAPI endpoints & decision orchestration
├── rules.py            # Deterministic validation & normalization rules
├── grok_client.py      # Grok API integration + safe fallback
├── templates/
│   └── index.html      # Live stage execution view & run history dashboard
├── requirements.txt    # Python dependencies
└── .gitignore          # Excludes .env and local cache files