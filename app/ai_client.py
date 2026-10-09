import json

from openai import OpenAI

from app.config import AI_API_KEY, AI_MODEL


def analyze_payments(prompt: str) -> dict:
    if not AI_API_KEY:
        raise RuntimeError("AI_API_KEY belum dikonfigurasi.")

    if not AI_MODEL:
        raise RuntimeError("AI_MODEL belum dikonfigurasi.")

    client = OpenAI(api_key=AI_API_KEY)

    response = client.responses.create(
        model=AI_MODEL,
        input=prompt,
    )

    output_text = response.output_text.strip()

    if not output_text:
        raise RuntimeError("AI mengembalikan response kosong.")

    try:
        return json.loads(output_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Response AI bukan JSON valid: {output_text}"
        ) from exc