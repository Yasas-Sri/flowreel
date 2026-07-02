"""Provider-agnostic LLM client.

Any OpenAI-compatible endpoint works: set LLM_BASE_URL, LLM_MODEL, LLM_API_KEY.
Temperature 0 everywhere; every response is validated against a pydantic
schema, invalid responses are retried with the error fed back, then hard-fail.
"""

import os

from pydantic import BaseModel, ValidationError


class LLMError(RuntimeError):
    pass


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()


def complete_json[T: BaseModel](prompt: str, schema: type[T], retries: int = 2) -> T:
    from openai import OpenAI  # deferred: pipeline stays importable without the SDK configured

    model = os.environ.get("LLM_MODEL")
    if not model:
        raise LLMError("LLM_MODEL is not set (also honors LLM_BASE_URL, LLM_API_KEY)")
    client = OpenAI(
        base_url=os.environ.get("LLM_BASE_URL"),
        api_key=os.environ.get("LLM_API_KEY", "unused"),
    )
    messages = [{"role": "user", "content": prompt}]
    last_err: Exception | None = None
    for _ in range(1 + retries):
        resp = client.chat.completions.create(model=model, messages=messages, temperature=0)
        text = resp.choices[0].message.content or ""
        try:
            return schema.model_validate_json(_strip_fences(text))
        except ValidationError as e:
            last_err = e
            messages += [
                {"role": "assistant", "content": text},
                {
                    "role": "user",
                    "content": f"That was not valid. Errors:\n{e}\n"
                    "Reply with ONLY the corrected JSON object, no prose, no code fences.",
                },
            ]
    raise LLMError(f"LLM failed to produce schema-valid JSON after {1 + retries} attempts: {last_err}")
