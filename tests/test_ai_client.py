from types import SimpleNamespace

import pytest

import app.ai_client as ai_client
from app.validator import AIAnalysisResult


def test_analyze_payments_uses_structured_output(monkeypatch):
    expected = AIAnalysisResult(
        summary="Satu transaksi perlu ditinjau.",
        total_transactions=1,
        suspicious_transactions=[],
    )

    class FakeResponses:
        def parse(self, **kwargs):
            assert kwargs["model"] == "test-model"
            assert kwargs["input"] == "minimized prompt"
            assert kwargs["text_format"] is AIAnalysisResult
            return SimpleNamespace(output_parsed=expected)

    monkeypatch.setattr(ai_client, "AI_API_KEY", "test-key")
    monkeypatch.setattr(ai_client, "AI_MODEL", "test-model")
    monkeypatch.setattr(
        ai_client,
        "OpenAI",
        lambda api_key: SimpleNamespace(responses=FakeResponses()),
    )

    assert ai_client.analyze_payments("minimized prompt") is expected


def test_missing_structured_output_raises_without_logging_response_text(
    monkeypatch,
):
    class FakeResponses:
        def parse(self, **kwargs):
            return SimpleNamespace(
                output_parsed=None,
                output_text="private transaction content",
            )

    monkeypatch.setattr(ai_client, "AI_API_KEY", "test-key")
    monkeypatch.setattr(ai_client, "AI_MODEL", "test-model")
    monkeypatch.setattr(
        ai_client,
        "OpenAI",
        lambda api_key: SimpleNamespace(responses=FakeResponses()),
    )

    with pytest.raises(RuntimeError) as error:
        ai_client.analyze_payments("minimized prompt")

    assert "private transaction content" not in str(error.value)
