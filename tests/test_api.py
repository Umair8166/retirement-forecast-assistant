import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool

from app.db import make_session_factory
from app.main import app, get_llm, get_session

FORECAST = dict(current_age=35, retirement_age=65, current_savings=10000, monthly_contribution=300)


class StubLLM:
    def complete(self, system, user):
        return json.dumps({"summary": "A clear summary of your forecast.", "key_points": ["Point one."], "suggested_actions": []})


@pytest.fixture
def client():
    factory = make_session_factory("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    def override_session():
        with factory() as s:
            yield s

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_llm] = lambda: StubLLM()
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_forecast_endpoint(client):
    r = client.post("/forecast", json=FORECAST)
    assert r.status_code == 200 and r.json()["years_to_retirement"] == 30


def test_forecast_rejects_bad_ages_with_422(client):
    assert client.post("/forecast", json={**FORECAST, "retirement_age": 30}).status_code == 422


def test_assistant_endpoint_returns_validated_output(client):
    r = client.post("/assistant", json={"forecast": FORECAST, "question": "Am I on track?"})
    assert r.status_code == 200 and r.json()["ai_generated"] is True


def test_assistant_without_api_key_still_answers_via_fallback(client):
    from app.llm import DisabledClient

    app.dependency_overrides[get_llm] = lambda: DisabledClient()
    r = client.post("/assistant", json={"forecast": FORECAST, "question": "Am I on track?"})
    assert r.status_code == 200 and r.json()["ai_generated"] is False


def test_save_and_list_scenarios(client):
    body = {"email": "a@example.com", "name": "base case", "forecast": FORECAST}
    assert client.post("/scenarios", json=body).status_code == 201
    assert client.post("/scenarios", json={**body, "name": "more saving"}).status_code == 201
    data = client.get("/scenarios").json()
    assert len(data) == 1 and len(data[0]["scenarios"]) == 2
