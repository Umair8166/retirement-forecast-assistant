import os
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from .assistant import explain_forecast
from .db import make_session_factory, save_scenario, users_with_scenarios
from .forecast import run_forecast
from .llm import AnthropicClient, DisabledClient
from .schemas import (
    AssistantRequest,
    AssistantResponse,
    ForecastInput,
    ForecastResult,
    ScenarioCreate,
)

app = FastAPI(title="Retirement Forecast Assistant")
_session_factory = None


def get_session():
    global _session_factory
    if _session_factory is None:
        _session_factory = make_session_factory(os.getenv("DATABASE_URL", "sqlite:///./app.db"))
    with _session_factory() as session:
        yield session


def get_llm():
    return AnthropicClient() if os.getenv("ANTHROPIC_API_KEY") else DisabledClient()


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent.parent / "static" / "index.html")


@app.post("/forecast", response_model=ForecastResult)
def forecast(body: ForecastInput):
    return run_forecast(body)


@app.post("/assistant", response_model=AssistantResponse)
def assistant(body: AssistantRequest, llm=Depends(get_llm)):
    return explain_forecast(llm, body, run_forecast(body.forecast))


@app.post("/scenarios", status_code=201)
def create_scenario(body: ScenarioCreate, session: Session = Depends(get_session)):
    result = run_forecast(body.forecast)
    s = save_scenario(
        session, body.email, body.name, body.forecast.model_dump(), result.projected_pot_todays_money
    )
    return {"id": s.id, "projected_pot_todays_money": s.projected_pot}


@app.get("/scenarios")
def list_scenarios(session: Session = Depends(get_session)):
    return [
        {"email": u.email, "scenarios": [{"name": s.name, "projected_pot": s.projected_pot} for s in u.scenarios]}
        for u in users_with_scenarios(session)
    ]
