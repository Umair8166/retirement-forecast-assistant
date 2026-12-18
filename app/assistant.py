"""AI assistant: explains a forecast using an LLM, and never trusts its output.

Flow: redact personal data -> ask for JSON -> validate against a schema ->
reject risky wording -> retry once with the error -> deterministic fallback.
"""
import json
import logging
import re
from typing import Protocol

from pydantic import ValidationError

from .schemas import (
    AssistantOutput,
    AssistantRequest,
    AssistantResponse,
    ForecastResult,
)

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You explain retirement forecasts to UK households in plain English. "
    "Use ONLY the numbers provided. Do not give regulated financial advice, "
    "do not recommend specific products, and never promise returns. "
    'Reply with JSON only, in this shape: {"summary": str, '
    '"key_points": [str, ...], "suggested_actions": [str, ...]}.'
)

BANNED_PHRASES = ("guaranteed", "risk-free", "cannot lose", "you should buy")

_REDACTIONS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
    (re.compile(r"\b[A-Za-z]{2}\s?\d{2}\s?\d{2}\s?\d{2}\s?[A-Da-d]\b"), "[ni-number]"),
    (re.compile(r"(?<!\w)(?:\+44|0)\s?\d[\d\s]{8,12}\d"), "[phone]"),
]


class LLMClient(Protocol):
    def complete(self, system: str, user: str) -> str: ...


def redact(text: str) -> str:
    for pattern, label in _REDACTIONS:
        text = pattern.sub(label, text)
    return text


def build_user_prompt(req: AssistantRequest, result: ForecastResult) -> str:
    return (
        f"Forecast numbers: {result.model_dump_json()}\n"
        f"Question: {redact(req.question)}"
    )


def parse_output(raw: str) -> AssistantOutput:
    """Raises ValueError/ValidationError if the model's reply is unusable."""
    cleaned = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    output = AssistantOutput.model_validate(json.loads(cleaned))
    text = " ".join([output.summary, *output.key_points, *output.suggested_actions])
    for phrase in BANNED_PHRASES:
        if phrase in text.lower():
            raise ValueError(f"banned phrase in output: {phrase!r}")
    return output


def fallback_output(result: ForecastResult) -> AssistantOutput:
    points = [
        f"Projected pot in today's money: £{result.projected_pot_todays_money:,.0f}.",
        f"That supports about £{result.sustainable_annual_income:,.0f} a year "
        "using a 4% withdrawal rate.",
    ]
    if result.on_track is False:
        points.append(f"This is about £{result.shortfall_annual:,.0f} a year short of your target.")
    return AssistantOutput(
        summary="Here is a summary of your forecast based on the numbers you entered.",
        key_points=points,
        suggested_actions=["Speak to a regulated adviser before making decisions."],
    )


def explain_forecast(
    client: LLMClient,
    req: AssistantRequest,
    result: ForecastResult,
    max_attempts: int = 2,
) -> AssistantResponse:
    prompt = build_user_prompt(req, result)
    made = 0
    for attempt in range(1, max_attempts + 1):
        made = attempt
        try:
            raw = client.complete(SYSTEM_PROMPT, prompt)
            return AssistantResponse(
                ai_generated=True, attempts=attempt, output=parse_output(raw)
            )
        except (ValueError, ValidationError) as exc:  # JSONDecodeError is a ValueError
            log.warning("LLM output rejected (attempt %s): %s", attempt, exc)
            prompt += f"\nYour last reply was invalid ({type(exc).__name__}). Return valid JSON only."
        except Exception:  # network error, timeout, missing API key...
            log.exception("LLM call failed (attempt %s)", attempt)
            break
    return AssistantResponse(
        ai_generated=False, attempts=made, output=fallback_output(result)
    )
