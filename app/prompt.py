import json


def build_payment_analysis_prompt(payments):
    payment_data = json.dumps(
        payments,
        default=str,
        indent=2,
    )

    return f"""
You are a payment transaction monitoring assistant.

Analyze the payment transactions below.

Your objectives:
1. Identify potentially suspicious transactions.
2. Determine a risk level.
3. Explain why the transaction is suspicious.
4. Provide a recommended action.

Risk levels:
- LOW
- MEDIUM
- HIGH

Rules:
- Use only the provided transaction data.
- Do not invent transaction information.
- Do not modify transaction values.
- Return ONLY valid JSON.
- If there are no suspicious transactions, return an empty array.

Required JSON format:

{{
  "summary": "short summary",
  "total_transactions": 0,
  "suspicious_transactions": [
    {{
      "reference": "PAY-001",
      "risk": "LOW",
      "reason": "reason",
      "recommendation": "recommendation"
    }}
  ]
}}

Payment transactions:

{payment_data}
""".strip()