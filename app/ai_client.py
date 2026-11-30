from openai import APIError, OpenAI
from pydantic import ValidationError

from app.config import AI_API_KEY, AI_MODEL
from app.validator import AIAnalysisResult


def analyze_payments(prompt: str) -> AIAnalysisResult:
    if not AI_API_KEY:
        raise RuntimeError("AI_API_KEY belum dikonfigurasi.")

    if not AI_MODEL:
        raise RuntimeError("AI_MODEL belum dikonfigurasi.")

    client = OpenAI(api_key=AI_API_KEY)

    try:
        response = client.responses.parse(
            model=AI_MODEL,
            input=prompt,
            text_format=AIAnalysisResult,
        )
    except APIError as exc:
        status_code = getattr(exc, "status_code", None)
        status = f"HTTP {status_code}" if status_code else "request failure"
        raise RuntimeError(f"AI analysis failed ({status}).") from None
    except ValidationError:
        raise RuntimeError(
            "AI response did not match the required analysis schema."
        ) from None

    if response.output_parsed is None:
        raise RuntimeError(
            "AI response did not contain a parsed payment analysis."
        )

    return response.output_parsed