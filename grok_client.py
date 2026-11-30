import json
import os
import re
from pathlib import Path

from openai import OpenAI

ENV_PATH = Path(__file__).parent / ".env"


def _load_env_file() -> None:
    if not ENV_PATH.exists():
        return
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def grok_semantic_review(payload: dict, rule_findings: list[dict]) -> dict:
    _load_env_file()
    api_key = os.getenv("XAI_API_KEY")
    if not api_key:
        return {
            "used_grok": False,
            "risk_notes": "XAI_API_KEY not set in .env or environment; used deterministic checks only.",
            "followup_message": "Please resolve the flagged onboarding items and resubmit.",
        }

    client = OpenAI(api_key=api_key, base_url="https://api.x.ai/v1")
    prompt = f"""
You are an AI Solutions Analyst reviewing a vendor onboarding submission.
Return STRICT JSON with keys:
- "risk_notes": concise 1-2 sentence cross-field risk assessment
- "followup_message": short email/message to vendor if action is needed, or "None required." if clean

Submission:
{json.dumps(payload, indent=2)}

Deterministic Findings:
{json.dumps(rule_findings, indent=2)}
"""
    try:
        resp = client.responses.create(
            model="grok-4.7",
            input=prompt,
        )
        raw = resp.output_text.strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.MULTILINE).strip()
        parsed = json.loads(raw)
        return {
            "used_grok": True,
            "risk_notes": str(parsed.get("risk_notes", "")).strip(),
            "followup_message": str(parsed.get("followup_message", "")).strip(),
        }
    except Exception as exc:
        return {
            "used_grok": False,
            "risk_notes": f"Grok fallback triggered ({type(exc).__name__}); rule engine remained authoritative.",
            "followup_message": "Please review and update the flagged fields before onboarding can proceed.",
        }