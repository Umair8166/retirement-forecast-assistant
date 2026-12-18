"""Forecast engine: projects a pension pot in today's money.

Assumptions (kept simple on purpose, and stated in the README):
- Returns and inflation are constant; contributions rise with inflation,
  so everything is expressed in today's money.
- Sustainable income uses a fixed 4% withdrawal rate.
"""
from .schemas import ForecastInput, ForecastResult

WITHDRAWAL_RATE = 0.04


def real_monthly_rate(annual_return_pct: float, inflation_pct: float) -> float:
    real_annual = (1 + annual_return_pct / 100) / (1 + inflation_pct / 100) - 1
    return (1 + real_annual) ** (1 / 12) - 1


def project_pot(inp: ForecastInput) -> float:
    months = (inp.retirement_age - inp.current_age) * 12
    r = real_monthly_rate(inp.annual_return_pct, inp.inflation_pct)
    balance = inp.current_savings
    for _ in range(months):
        balance = balance * (1 + r) + inp.monthly_contribution
    return balance


def run_forecast(inp: ForecastInput) -> ForecastResult:
    pot = project_pot(inp)
    income = pot * WITHDRAWAL_RATE
    on_track = None
    shortfall = None
    if inp.target_annual_income is not None:
        on_track = income >= inp.target_annual_income
        shortfall = 0.0 if on_track else round(inp.target_annual_income - income, 2)
    return ForecastResult(
        years_to_retirement=inp.retirement_age - inp.current_age,
        projected_pot_todays_money=round(pot, 2),
        sustainable_annual_income=round(income, 2),
        on_track=on_track,
        shortfall_annual=shortfall,
    )
