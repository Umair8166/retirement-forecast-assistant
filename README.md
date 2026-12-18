# Retirement Forecast Assistant

A small full-stack sample: a forecast engine, an LLM assistant that explains the
result, and a tiny web page. It is built around one idea: **never trust the model's
output** - validate it, retry once, and fall back to a plain answer.

Python 3.12 · FastAPI · Pydantic · SQLAlchemy (SQLite) · Anthropic API · pytest

## Run it

```bash
pip install -r requirements.txt
pytest                                   # 29 tests, no API key needed
uvicorn app.main:app --reload            # open http://localhost:8000
export ANTHROPIC_API_KEY=...             # optional: enables the live assistant
```

Without an API key the assistant still answers, using the deterministic fallback
(`ai_generated: false` in the response).

## What it shows

| Area | Where | Notes |
|---|---|---|
| Forecast engine | `app/forecast.py` | Pot in today's money, 4% withdrawal rate, on-track / shortfall. Tested against the closed-form annuity formula. |
| LLM with structured output | `app/assistant.py` | Strict JSON schema (Pydantic), banned-phrase check ("guaranteed", ...), one retry that tells the model what was wrong, then a deterministic fallback. |
| What happens when the model is wrong | `tests/test_assistant.py` | Bad JSON, schema violations, risky wording, timeouts - all covered with a fake LLM. |
| Data privacy | `app/assistant.py` | Emails, UK phone numbers and NI numbers are redacted before anything is sent to the model. |
| API and data model | `app/main.py`, `app/db.py` | Validated inputs (422 on bad data), User -> Scenario one-to-many. |
| SQL / N+1 | `app/db.py`, `tests/test_db.py` | A test proves the naive query costs 1+N queries and `selectinload` costs 2, whatever N is. |

## Assumptions and limits

- Constant return and inflation; contributions rise with inflation (all numbers in today's money).
- Fixed 4% withdrawal rate. No tax, fees, state pension or sequence-of-returns risk.
- This is an educational sample, not financial advice.
- The front end is deliberately a single static page. Next step: a React + TypeScript UI.

## How it was built

I used an AI coding assistant for a first draft, then reviewed, tested and corrected
it myself (for example, a test compared rounded output with a 1e-9 tolerance and
failed; a fallback reported the wrong attempt count). Every behaviour above has a test.
