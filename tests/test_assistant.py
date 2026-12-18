import json

from app.assistant import SYSTEM_PROMPT, build_user_prompt, explain_forecast, parse_output, redact
from app.forecast import run_forecast
from app.schemas import AssistantRequest, ForecastInput

GOOD = json.dumps(
    {
        "summary": "You are close to your target based on these numbers.",
        "key_points": ["Pot of about 100k in today's money."],
        "suggested_actions": ["Consider speaking to an adviser."],
    }
)


class FakeLLM:
    """Returns queued replies; an Exception in the queue is raised."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts = []

    def complete(self, system, user):
        self.prompts.append(user)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def setup():
    fi = ForecastInput(
        current_age=35, retirement_age=65, current_savings=10_000,
        monthly_contribution=300, target_annual_income=20_000,
    )
    return AssistantRequest(forecast=fi, question="Am I on track?"), run_forecast(fi)


def test_valid_reply_is_used_first_time():
    req, result = setup()
    resp = explain_forecast(FakeLLM(GOOD), req, result)
    assert resp.ai_generated and resp.attempts == 1


def test_markdown_fenced_json_is_accepted():
    req, result = setup()
    resp = explain_forecast(FakeLLM(f"```json\n{GOOD}\n```"), req, result)
    assert resp.ai_generated


def test_invalid_then_valid_retries_once_and_tells_model_why():
    req, result = setup()
    llm = FakeLLM("sorry, here you go: not json", GOOD)
    resp = explain_forecast(llm, req, result)
    assert resp.ai_generated and resp.attempts == 2
    assert "invalid" in llm.prompts[1]


def test_always_invalid_falls_back_to_deterministic_answer():
    req, result = setup()
    resp = explain_forecast(FakeLLM("nope", '{"summary": "x"}'), req, result)
    assert not resp.ai_generated
    assert f"{result.projected_pot_todays_money:,.0f}" in " ".join(resp.output.key_points)


def test_schema_violation_is_rejected():
    req, result = setup()
    bad = json.dumps({"summary": "short", "key_points": []})
    assert not explain_forecast(FakeLLM(bad, bad), req, result).ai_generated


def test_banned_wording_is_rejected():
    bad = json.dumps({"summary": "Returns are guaranteed at this level.", "key_points": ["ok"], "suggested_actions": []})
    req, result = setup()
    assert not explain_forecast(FakeLLM(bad, bad), req, result).ai_generated


def test_api_failure_does_not_crash_and_does_not_retry():
    req, result = setup()
    llm = FakeLLM(TimeoutError("slow"))
    resp = explain_forecast(llm, req, result)
    assert not resp.ai_generated and len(llm.prompts) == 1 and resp.attempts == 1


def test_personal_data_is_redacted_before_reaching_the_model():
    text = "I'm jo@example.com, NI QQ123456C, phone 07700 900123 - am I ok?"
    cleaned = redact(text)
    assert "jo@example.com" not in cleaned and "QQ123456C" not in cleaned and "900123" not in cleaned
    req, result = setup()
    req.question = text
    assert "jo@example.com" not in build_user_prompt(req, result)


def test_system_prompt_forbids_advice_and_promises():
    assert "regulated financial advice" in SYSTEM_PROMPT and "never promise" in SYSTEM_PROMPT
    assert parse_output(GOOD).key_points
