from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from statistics import median
from zoneinfo import ZoneInfo

from app.validator import SuspiciousTransaction


HIGH_AMOUNT_MINIMUM = Decimal("1000000")
REPEAT_WINDOW = timedelta(minutes=10)
REPEAT_COUNT = 3
HIGH_FREQUENCY_COUNT = 5
RISK_LEVELS = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}


def _as_datetime(value, timezone):
    if isinstance(value, datetime):
        created_at = value
    elif isinstance(value, str):
        try:
            created_at = datetime.fromisoformat(value)
        except ValueError:
            return None
    else:
        return None

    if created_at.tzinfo is None:
        return created_at.replace(tzinfo=timezone)
    return created_at.astimezone(timezone)


def get_analysis_window(now=None, timezone_name="UTC"):
    timezone = ZoneInfo(timezone_name)
    now = now or datetime.now(timezone)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone)
    else:
        now = now.astimezone(timezone)

    start = datetime.combine(now.date(), time.min, tzinfo=timezone)
    end = datetime.combine(
        now.date() + timedelta(days=1),
        time.min,
        tzinfo=timezone,
    )
    return start.replace(tzinfo=None), end.replace(tzinfo=None), start.date()


def detect_anomalies(payments, timezone_name="UTC"):
    timezone = ZoneInfo(timezone_name)
    findings = defaultdict(list)
    high_risk_references = set()
    amounts_by_currency = defaultdict(list)

    for payment in payments:
        amounts_by_currency[payment["currency"]].append(
            Decimal(str(payment["amount"]))
        )

    thresholds = {
        currency: max(median(amounts) * 3, HIGH_AMOUNT_MINIMUM)
        for currency, amounts in amounts_by_currency.items()
    }

    customer_times = defaultdict(list)
    repeated_groups = defaultdict(list)

    for payment in payments:
        reference = payment["reference"]
        customer_id = payment.get("customer_id")
        currency = payment["currency"]
        amount = Decimal(str(payment["amount"]))
        created_at = _as_datetime(payment.get("created_at"), timezone)

        if amount > thresholds[currency]:
            findings[reference].append(
                f"Nominal {amount} {currency} melebihi ambang anomali "
                f"{thresholds[currency]} {currency}."
            )

        if customer_id is None or created_at is None:
            continue

        customer_times[customer_id].append((created_at, reference))
        repeated_groups[
            (customer_id, currency, amount)
        ].append((created_at, reference))

    for transactions in repeated_groups.values():
        transactions.sort()
        start = 0
        for end, (created_at, _) in enumerate(transactions):
            while created_at - transactions[start][0] > REPEAT_WINDOW:
                start += 1
            if end - start + 1 >= REPEAT_COUNT:
                for _, reference in transactions[start : end + 1]:
                    high_risk_references.add(reference)
                    findings[reference].append(
                        "Transaksi dengan nominal dan mata uang sama "
                        "berulang sedikitnya 3 kali dalam 10 menit."
                    )

    for transactions in customer_times.values():
        transactions.sort()
        start = 0
        for end, (created_at, _) in enumerate(transactions):
            while created_at - transactions[start][0] > REPEAT_WINDOW:
                start += 1
            if end - start + 1 >= HIGH_FREQUENCY_COUNT:
                for _, reference in transactions[start : end + 1]:
                    high_risk_references.add(reference)
                    findings[reference].append(
                        "Frekuensi transaksi pelanggan mencapai sedikitnya "
                        "5 transaksi dalam 10 menit."
                    )

    return [
        {
            "reference": reference,
            "risk": "HIGH" if reference in high_risk_references else "MEDIUM",
            "findings": list(dict.fromkeys(reasons)),
        }
        for reference, reasons in sorted(findings.items())
    ]


def build_transaction_metrics(
    payments,
    suspicious_transactions,
    today=None,
    timezone_name="UTC",
):
    timezone = ZoneInfo(timezone_name)
    today = today or datetime.now(timezone).date()
    status_counts = Counter(
        str(payment["status"]).upper() for payment in payments
    )
    failed_today = 0

    for payment in payments:
        if str(payment["status"]).upper() != "FAILED":
            continue
        created_at = _as_datetime(payment.get("created_at"), timezone)
        if created_at and created_at.astimezone(timezone).date() == today:
            failed_today += 1

    prior_high_risk = sum(
        1
        for payment in payments
        if payment.get("already_processed_today") is True
        and payment.get("risk_level") == "HIGH"
    )
    current_high_risk = sum(
        transaction.risk == "HIGH"
        for transaction in suspicious_transactions
    )

    return {
        "total_transactions": len(payments),
        "failed_transactions_today": failed_today,
        "high_risk_transactions": prior_high_risk + current_high_risk,
        "status_counts": dict(sorted(status_counts.items())),
    }


def merge_anomaly_findings(analysis, anomaly_findings):
    transactions = {
        item.reference: item for item in analysis.suspicious_transactions
    }

    for finding in anomaly_findings:
        reference = finding["reference"]
        reasons = finding["findings"]
        transaction = transactions.get(reference)

        if transaction is None:
            transactions[reference] = SuspiciousTransaction(
                reference=reference,
                risk=finding["risk"],
                reason=" ".join(reasons),
                recommendation=(
                    "Tinjau transaksi dan verifikasi dengan pelanggan "
                    "sebelum penyelesaian."
                ),
                anomalies=reasons,
            )
            continue

        risk = max(
            (transaction.risk, finding["risk"]),
            key=RISK_LEVELS.__getitem__,
        )

        transactions[reference] = transaction.model_copy(
            update={
                "risk": risk,
                "reason": transaction.reason.strip() or " ".join(reasons),
                "anomalies": list(dict.fromkeys(transaction.anomalies + reasons)),
            }
        )

    return analysis.model_copy(
        update={
            "suspicious_transactions": list(transactions.values()),
            "total_transactions": analysis.total_transactions,
        }
    )
