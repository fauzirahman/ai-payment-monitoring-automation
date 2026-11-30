import json

import psycopg

from app.config import APP_TIMEZONE_INFO, DB_CONFIG


class PaymentBatchAlreadyProcessed(RuntimeError):
    pass


def get_connection():
    connection = psycopg.connect(**DB_CONFIG)
    connection.execute(
        "SELECT set_config('TimeZone', %s, false)",
        (APP_TIMEZONE_INFO.key,),
    )
    return connection


def get_payments_for_analysis(analysis_date, start_at, end_at):
    query = """
        SELECT
            p.id,
            p.reference,
            p.amount,
            p.currency,
            p.status,
            p.customer_id,
            p.created_at,
            (i.payment_reference IS NOT NULL) AS already_processed_today,
            i.risk_level
        FROM payments AS p
        LEFT JOIN payment_analysis_items AS i
            ON i.analysis_date = %s
            AND i.payment_reference = p.reference
        WHERE p.created_at >= %s
          AND p.created_at < %s
        ORDER BY p.created_at, p.id
    """

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (analysis_date, start_at, end_at))

            columns = [
                description.name
                for description in cursor.description
            ]

            rows = cursor.fetchall()

    return [
        dict(zip(columns, row))
        for row in rows
    ]


def save_ai_analysis(
    run_id,
    analysis,
    metrics,
    anomaly_findings,
    analysis_date,
    payment_references,
):
    query = """
        INSERT INTO ai_payment_analysis (
            run_id,
            summary,
            total_transactions,
            suspicious_transactions,
            metrics,
            anomaly_findings
        )
        VALUES (
            %s,
            %s,
            %s,
            %s::jsonb,
            %s::jsonb,
            %s::jsonb
        )
        RETURNING id
    """

    suspicious_transactions = [
        item.model_dump()
        for item in analysis.suspicious_transactions
    ]

    high_risk_transactions = [
        item
        for item in analysis.suspicious_transactions
        if item.risk == "HIGH"
    ]
    risk_by_reference = {
        item.reference: item.risk
        for item in analysis.suspicious_transactions
    }

    with get_connection() as connection:
        with connection.cursor() as cursor:
            claimed_references = []
            for reference in payment_references:
                cursor.execute(
                    """
                    INSERT INTO payment_analysis_items (
                        analysis_date,
                        payment_reference,
                        run_id,
                        risk_level
                    )
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (analysis_date, payment_reference) DO NOTHING
                    RETURNING payment_reference
                    """,
                    (
                        analysis_date,
                        reference,
                        run_id,
                        risk_by_reference.get(reference, "LOW"),
                    ),
                )
                if cursor.fetchone():
                    claimed_references.append(reference)

            if len(claimed_references) != len(payment_references):
                raise PaymentBatchAlreadyProcessed(
                    "At least one payment was processed by another run."
                )

            cursor.execute(
                query,
                (
                    run_id,
                    analysis.summary,
                    analysis.total_transactions,
                    json.dumps(suspicious_transactions, default=str),
                    json.dumps(metrics, default=str),
                    json.dumps(anomaly_findings, default=str),
                ),
            )

            result = cursor.fetchone()
            for transaction in high_risk_transactions:
                cursor.execute(
                    """
                    INSERT INTO payment_alerts (
                        run_id,
                        payment_reference,
                        explanation,
                        recommendation
                    )
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (run_id, payment_reference) DO NOTHING
                    """,
                    (
                        run_id,
                        transaction.reference,
                        transaction.reason,
                        transaction.recommendation,
                    ),
                )

        connection.commit()

    return result[0]