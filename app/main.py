import logging
import uuid
from datetime import datetime
from pathlib import Path

from app.ai_client import analyze_payments
from app.database import get_payments, save_ai_analysis
from app.prompt import build_payment_analysis_prompt
from app.report import generate_csv_report
from app.validator import validate_ai_result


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
        # 1. Read PostgreSQL
        payments = get_payments()

        logger.info(
            "Retrieved %s payments from PostgreSQL",
            len(payments),
        )

        if not payments:
            logger.warning("No payments found.")
            return

        # 2. Build prompt
        prompt = build_payment_analysis_prompt(payments)

        logger.info("Payment analysis prompt created")

        # 3. Call AI
        ai_response = analyze_payments(prompt)

        logger.info("AI response received")

        # 4. Validate with Pydantic
        analysis = validate_ai_result(ai_response)

        logger.info(
            "AI response validated successfully"
        )

        # 5. Save analysis to PostgreSQL
        analysis_id = save_ai_analysis(
            run_id,
            analysis,
        )

        logger.info(
            "AI analysis saved to PostgreSQL. ID=%s",
            analysis_id,
        )

        # 6. Generate CSV
        timestamp = datetime.now().strftime(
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

    except Exception:
        logger.exception(
            "Automation failed"
        )
        raise


if __name__ == "__main__":
    main()