import json


def build_payment_analysis_prompt(payments, anomaly_findings=None):
    findings = anomaly_findings or []
    flagged_references = {item["reference"] for item in findings}
    payment_data = [
        {
            key: payment[key]
            for key in ("reference", "amount", "currency", "status", "created_at")
            if key in payment
        }
        for payment in payments
        if payment["reference"] in flagged_references
    ]
    payment_data = json.dumps(
        payment_data,
        default=str,
        indent=2,
    )
    known_anomalies = json.dumps(
        findings,
        ensure_ascii=False,
        indent=2,
    )

    return f"""
You are a payment transaction monitoring assistant.

Explain the rule-based transaction anomalies below.

Your objectives:
1. Assess the risk level for each supplied transaction.
2. Explain the risk using only the supplied anomaly evidence.
3. Provide a recommended action for human review.

Risk levels:
- LOW
- MEDIUM
- HIGH

Rules:
- Use only the provided transaction data.
- Do not invent transaction information.
- Do not modify transaction values.
- A deterministic anomaly is a review signal, not proof of fraud.
- Include each supplied transaction reference exactly once.
- Do not lower a HIGH rule-based risk.

The response schema is enforced by the API. Return a concise summary and one
explanation per supplied transaction.

Rule-flagged transactions (customer identifiers are intentionally omitted):

{payment_data}

Rule evidence:

{known_anomalies}
""".strip()