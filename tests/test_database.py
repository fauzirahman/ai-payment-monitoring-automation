import pytest

import app.database as database
from app.database import PaymentBatchAlreadyProcessed
from app.validator import AIAnalysisResult


class DuplicateBatchCursor:
    def __init__(self):
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, parameters=None):
        self.statements.append(query)

    def fetchone(self):
        return None


class DuplicateBatchConnection:
    def __init__(self):
        self.cursor_instance = DuplicateBatchCursor()
        self.rolled_back = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.rolled_back = exc_type is not None
        return False

    def cursor(self):
        return self.cursor_instance


def test_duplicate_payment_batch_rolls_back_before_creating_analysis(
    monkeypatch,
):
    connection = DuplicateBatchConnection()
    monkeypatch.setattr(database, "get_connection", lambda: connection)
    analysis = AIAnalysisResult(
        summary="Duplicate batch",
        total_transactions=1,
        suspicious_transactions=[],
    )

    with pytest.raises(PaymentBatchAlreadyProcessed):
        database.save_ai_analysis(
            "00000000-0000-0000-0000-000000000001",
            analysis,
            {},
            [],
            analysis_date=None,
            payment_references=["PAY-001"],
        )

    statements = connection.cursor_instance.statements
    assert len(statements) == 1
    assert "ON CONFLICT (analysis_date, payment_reference) DO NOTHING" in (
        statements[0]
    )
    assert connection.rolled_back
