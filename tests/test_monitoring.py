from datetime import date, datetime, timedelta, timezone

from app.monitoring import (
    build_transaction_metrics,
    detect_anomalies,
    get_analysis_window,
    merge_anomaly_findings,
)
from app.prompt import build_payment_analysis_prompt
from app.validator import validate_ai_result


def payment(reference, amount, created_at, customer_id="CUS-1"):
    return {
        "reference": reference,
        "amount": amount,
        "currency": "IDR",
        "status": "SUCCESS",
        "customer_id": customer_id,
        "created_at": created_at,
    }


def test_detects_large_repeated_and_high_frequency_transactions():
    base = datetime(2026, 11, 30, 8, 0)
    payments = [
        payment(f"PAY-{index}", 100_000, base + timedelta(minutes=index))
        for index in range(5)
    ]
    payments.append(payment("PAY-LARGE", 5_000_000, base + timedelta(minutes=6)))

    findings = {
        item["reference"]: item["findings"]
        for item in detect_anomalies(payments)
    }

    assert "Nominal" in findings["PAY-LARGE"][0]
    assert any("berulang" in reason for reason in findings["PAY-0"])
    assert any("Frekuensi" in reason for reason in findings["PAY-4"])


def test_counts_failed_today_and_merged_high_risk_transactions():
    today = date(2026, 11, 30)
    payments = [
        {
            **payment("PAY-FAILED-TODAY", 100_000, datetime(2026, 11, 30, 7)),
            "status": "FAILED",
        },
        {
            **payment("PAY-FAILED-YESTERDAY", 100_000, datetime(2026, 11, 29, 7)),
            "status": "FAILED",
        },
        payment("PAY-REPEAT", 100_000, datetime(2026, 11, 30, 8)),
        payment("PAY-REPEAT-2", 100_000, datetime(2026, 11, 30, 8, 1)),
        payment("PAY-REPEAT-3", 100_000, datetime(2026, 11, 30, 8, 2)),
    ]
    analysis = validate_ai_result(
        {
            "summary": "Analisis selesai",
            "total_transactions": len(payments),
            "suspicious_transactions": [
                {
                    "reference": "PAY-REPEAT",
                    "risk": "LOW",
                    "reason": "AI menemukan pola yang perlu diperiksa.",
                    "recommendation": "Tinjau transaksi.",
                }
            ],
        }
    )

    findings = detect_anomalies(payments)
    merged = merge_anomaly_findings(analysis, findings)
    metrics = build_transaction_metrics(
        payments,
        merged.suspicious_transactions,
        today=today,
    )

    assert metrics["failed_transactions_today"] == 1
    assert metrics["high_risk_transactions"] == 3
    assert all(
        transaction.risk == "HIGH"
        for transaction in merged.suspicious_transactions
    )
    merged_repeat = next(
        item
        for item in merged.suspicious_transactions
        if item.reference == "PAY-REPEAT"
    )
    assert "AI menemukan pola" in merged_repeat.reason
    assert "berulang" not in merged_repeat.reason
    assert merged_repeat.anomalies


def test_prompt_only_contains_rule_flagged_minimal_transaction_fields():
    payments = [
        {
            **payment("PAY-FLAGGED", 5_000_000, datetime(2026, 11, 30, 8)),
            "customer_id": "SENSITIVE-CUSTOMER-ID",
        },
        payment("PAY-NORMAL", 100_000, datetime(2026, 11, 30, 8, 1)),
    ]
    prompt = build_payment_analysis_prompt(
        payments,
        [
            {
                "reference": "PAY-FLAGGED",
                "risk": "MEDIUM",
                "findings": ["Nominal transaksi di atas ambang."],
            }
        ],
    )

    assert "PAY-FLAGGED" in prompt
    assert "PAY-NORMAL" not in prompt
    assert "SENSITIVE-CUSTOMER-ID" not in prompt
    assert "customer_id" not in prompt


def test_analysis_window_and_metrics_use_configured_timezone():
    now = datetime(2026, 11, 30, 18, 30, tzinfo=timezone.utc)
    start, end, analysis_date = get_analysis_window(
        now,
        timezone_name="Asia/Jakarta",
    )

    assert start == datetime(2026, 12, 1)
    assert end == datetime(2026, 12, 2)
    assert analysis_date == date(2026, 12, 1)

    payments = [
        {
            **payment(
                "PAY-FAILED",
                100_000,
                datetime(2026, 11, 30, 18, 30, tzinfo=timezone.utc),
            ),
            "status": "FAILED",
            "already_processed_today": True,
            "risk_level": "HIGH",
        }
    ]
    metrics = build_transaction_metrics(
        payments,
        [],
        today=analysis_date,
        timezone_name="Asia/Jakarta",
    )

    assert metrics["failed_transactions_today"] == 1
    assert metrics["high_risk_transactions"] == 1
