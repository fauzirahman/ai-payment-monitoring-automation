import psycopg

from app.config import DB_CONFIG


def get_connection():
    return psycopg.connect(**DB_CONFIG)


def get_payments():
    query = """
        SELECT
            id,
            reference,
            amount,
            currency,
            status,
            customer_id,
            created_at
        FROM payments
        ORDER BY created_at DESC
    """

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query)

            columns = [
                description.name
                for description in cursor.description
            ]

            rows = cursor.fetchall()

    return [
        dict(zip(columns, row))
        for row in rows
    ]


def save_ai_analysis(run_id, analysis):
    query = """
        INSERT INTO ai_payment_analysis (
            run_id,
            summary,
            total_transactions,
            suspicious_transactions
        )
        VALUES (
            %s,
            %s,
            %s,
            %s::jsonb
        )
        RETURNING id
    """

    suspicious_transactions = [
        item.model_dump()
        for item in analysis.suspicious_transactions
    ]

    import json

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                query,
                (
                    run_id,
                    analysis.summary,
                    analysis.total_transactions,
                    json.dumps(suspicious_transactions),
                ),
            )

            result = cursor.fetchone()

        connection.commit()

    return result[0]