import json

from backend.app.errors import UpstreamError


def complete_json(llm, system, prompt, max_tokens=1800):
    if not llm.available:
        raise UpstreamError("Quiz generation requires a language model")

    try:
        raw = llm.complete(
            system,
            prompt,
            temperature=0,
            max_tokens=max_tokens
        ).strip()

        if raw.startswith("```json") and raw.endswith("```"):
            raw = raw[7:-3].strip()
        elif raw.startswith("```") and raw.endswith("```"):
            raw = raw[3:-3].strip()

        data = json.loads(raw)

        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")

        return data

    except Exception as exc:
        raise UpstreamError(
            "Invalid or unavailable LLM response"
        ) from exc
