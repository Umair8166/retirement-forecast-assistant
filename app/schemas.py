from pydantic import BaseModel, Field, model_validator


class ForecastInput(BaseModel):
    current_age: int = Field(ge=18, le=80)
    retirement_age: int = Field(ge=40, le=85)
    current_savings: float = Field(ge=0)
    monthly_contribution: float = Field(ge=0)
    annual_return_pct: float = Field(default=5.0, ge=-5, le=15)
    inflation_pct: float = Field(default=2.5, ge=0, le=15)
    target_annual_income: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def check_ages(self):
        if self.retirement_age <= self.current_age:
            raise ValueError("retirement_age must be greater than current_age")
        return self


class ForecastResult(BaseModel):
    years_to_retirement: int
    projected_pot_todays_money: float
    sustainable_annual_income: float
    on_track: bool | None = None
    shortfall_annual: float | None = None


class AssistantOutput(BaseModel):
    """The only shape we accept from the LLM."""

    summary: str = Field(min_length=10, max_length=600)
    key_points: list[str] = Field(min_length=1, max_length=5)
    suggested_actions: list[str] = Field(default_factory=list, max_length=5)


class AssistantRequest(BaseModel):
    forecast: ForecastInput
    question: str = Field(min_length=3, max_length=500)


class AssistantResponse(BaseModel):
    ai_generated: bool  # False means the deterministic fallback was used
    attempts: int
    output: AssistantOutput


class ScenarioCreate(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    name: str = Field(min_length=1, max_length=80)
    forecast: ForecastInput
