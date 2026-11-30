import logging
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.ai_client import analyze_payments
from app.config import APP_TIMEZONE
from app.database import (
    PaymentBatchAlreadyProcessed,
    get_payments_for_analysis,
    save_ai_analysis,
)
from app.monitoring import (
    build_transaction_metrics,
    detect_anomalies,
    get_analysis_window,
    merge_anomaly_findings,
)
from app.prompt import build_payment_analysis_prompt
from app.report import generate_csv_report
from app.validator import AIAnalysisResult, validate_ai_result


BASE_DIR = Path(__file__).resolve().parent.parent

LOG_DIR = BASE_DIR / "logs"
REPORT_DIR = BASE_DIR / "reports"

LOG_DIR.mkdir(exist_ok=True)
REPORT_DIR.mkdir(exist_ok=True)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "automation.log",
            encoding="utf-8",
        ),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)


def main():
    run_id = uuid.uuid4()

    logger.info("Starting payment monitoring automation")
    logger.info("Run ID: %s", run_id)

    try:
        # 1. Read only today's unprocessed payments, retaining same-day context.
        start_at, end_at, analysis_date = get_analysis_window(
            timezone_name=APP_TIMEZONE,
        )
        day_payments = get_payments_for_analysis(
            analysis_date,
            start_at,
            end_at,
        )
        payments = [
            {
                key: value
                for key, value in payment.items()
                if key != "already_processed_today"
            }
            for payment in day_payments
            if not payment["already_processed_today"]
        ]

        logger.info(
            "Found %s new payments out of %s for %s",
            len(payments),
            len(day_payments),
            analysis_date,
        )

        if not payments:
            logger.info("No unprocessed payments for %s.", analysis_date)
            return

        # 2. Detect anomalies using today's data, but explain only new findings.
        context_payments = [
            {
                key: value
                for key, value in payment.items()
                if key != "already_processed_today"
            }
            for payment in day_payments
        ]
        new_references = {payment["reference"] for payment in payments}
        anomaly_findings = [
            finding
            for finding in detect_anomalies(
                context_payments,
                timezone_name=APP_TIMEZONE,
            )
            if finding["reference"] in new_references
        ]
        logger.info(
            "Detected anomalies for %s payments",
            len(anomaly_findings),
        )

        # 3. Call AI only for rule-flagged transactions and minimize its input.
        flagged_references = {
            finding["reference"] for finding in anomaly_findings
        }
        flagged_payments = [
            payment
            for payment in payments
            if payment["reference"] in flagged_references
        ]
        if flagged_payments:
            prompt = build_payment_analysis_prompt(
                flagged_payments,
                anomaly_findings,
            )
            ai_response = analyze_payments(prompt)
            analysis = validate_ai_result(ai_response)
            unknown_references = {
                item.reference
                for item in analysis.suspicious_transactions
                if item.reference not in flagged_references
            }
            if unknown_references:
                raise ValueError(
                    "AI returned unflagged payment references: "
                    + ", ".join(sorted(unknown_references))
                )
        else:
            analysis = AIAnalysisResult(
                summary="Tidak ditemukan anomali berdasarkan aturan.",
                total_transactions=len(payments),
            )

        analysis = analysis.model_copy(
            update={"total_transactions": len(payments)}
        )
        analysis = merge_anomaly_findings(analysis, anomaly_findings)

        logger.info(
            "Analysis completed for %s new payments",
            len(payments),
        )

        metrics = build_transaction_metrics(
            day_payments,
            analysis.suspicious_transactions,
            today=analysis_date,
            timezone_name=APP_TIMEZONE,
        )
        logger.info(
            "Transactions today: failed=%s; high risk=%s",
            metrics["failed_transactions_today"],
            metrics["high_risk_transactions"],
        )

        # 4. Save analysis, alerts, and idempotency markers to PostgreSQL.
        analysis_id = save_ai_analysis(
            run_id,
            analysis,
            metrics,
            anomaly_findings,
            analysis_date,
            sorted(new_references),
        )

        logger.info(
            "Payment analysis saved to PostgreSQL. ID=%s",
            analysis_id,
        )

        for transaction in analysis.suspicious_transactions:
            if transaction.risk == "HIGH":
                logger.warning(
                    "HIGH risk alert for %s: %s",
                    transaction.reference,
                    transaction.reason,
                )

        # 5. Generate CSV with risk and deterministic anomaly details.
        timestamp = datetime.now(ZoneInfo(APP_TIMEZONE)).strftime(
            "%Y%m%d_%H%M%S"
        )

        report_path = (
            REPORT_DIR
            / f"suspicious_payments_{timestamp}.csv"
        )

        generate_csv_report(
            analysis,
            report_path,
        )

        logger.info(
            "CSV report generated: %s",
            report_path,
        )

        logger.info(
            "Automation completed successfully"
        )

    except PaymentBatchAlreadyProcessed as exc:
        logger.info("Skipping duplicate batch: %s", exc)
    except Exception:
        logger.exception(
            "Automation failed"
        )
        raise


if __name__ == "__main__":
    main()