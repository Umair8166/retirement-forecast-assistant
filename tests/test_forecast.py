import pytest
from pydantic import ValidationError

from app.forecast import real_monthly_rate, run_forecast
from app.schemas import ForecastInput


def make(**over):
    base = dict(current_age=35, retirement_age=65, current_savings=10_000, monthly_contribution=500)
    return ForecastInput(**{**base, **over})


def test_zero_real_return_is_plain_addition():
    # return == inflation -> real return 0 -> pot = savings + contributions
    result = run_forecast(make(annual_return_pct=2.5, inflation_pct=2.5))
    assert result.projected_pot_todays_money == pytest.approx(10_000 + 500 * 12 * 30, abs=0.01)


def test_matches_closed_form_annuity():
    inp = make(annual_return_pct=6, inflation_pct=2)
    r = real_monthly_rate(6, 2)
    n = 30 * 12
    expected = 10_000 * (1 + r) ** n + 500 * ((1 + r) ** n - 1) / r
    assert run_forecast(inp).projected_pot_todays_money == pytest.approx(expected, abs=0.01)  # result is rounded to pennies


def test_higher_contribution_gives_bigger_pot():
    low = run_forecast(make(monthly_contribution=100)).projected_pot_todays_money
    high = run_forecast(make(monthly_contribution=900)).projected_pot_todays_money
    assert high > low


def test_income_uses_4_percent_rule():
    result = run_forecast(make())
    assert result.sustainable_annual_income == pytest.approx(result.projected_pot_todays_money * 0.04, abs=0.01)


def test_on_track_and_shortfall():
    result = run_forecast(make(target_annual_income=1_000_000))
    assert result.on_track is False
    assert result.shortfall_annual > 0
    ok = run_forecast(make(target_annual_income=1))
    assert ok.on_track is True and ok.shortfall_annual == 0


def test_no_target_means_no_verdict():
    result = run_forecast(make())
    assert result.on_track is None and result.shortfall_annual is None


@pytest.mark.parametrize(
    "bad",
    [
        dict(retirement_age=35),  # same as current age
        dict(retirement_age=30),  # before current age
        dict(current_savings=-1),
        dict(monthly_contribution=-5),
        dict(current_age=10),
        dict(inflation_pct=50),
    ],
)
def test_invalid_input_is_rejected(bad):
    with pytest.raises(ValidationError):
        make(**bad)
