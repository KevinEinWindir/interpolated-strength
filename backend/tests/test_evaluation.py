"""Tests of the strength models on simulated lifters (app/evaluation.py).

These are the project's "tests of the prediction models": they check the
conclusions that app/strength_math.py relies on when it picks a model.
"""

import pytest

from app.evaluation import SCENARIOS, evaluate

TO_FAILURE, TYPICAL = SCENARIOS.values()


@pytest.fixture(scope="module")
def results() -> dict[str, dict[str, tuple[float, float]]]:
    """Both scenarios, simulated once and shared by the tests in this file."""
    return {"to failure": evaluate(TO_FAILURE), "typical": evaluate(TYPICAL)}


def mae(results: dict, scenario: str, model: str) -> float:
    """Mean absolute error, in percent, of one model in one scenario."""
    return results[scenario][model][0]


def test_the_simulation_is_reproducible() -> None:
    """The same seed gives exactly the same numbers; another seed does not."""
    assert evaluate(TYPICAL, seed=1) == evaluate(TYPICAL, seed=1)
    assert evaluate(TYPICAL, seed=1) != evaluate(TYPICAL, seed=2)


def test_every_model_is_within_ten_percent_on_average(results: dict) -> None:
    """A sanity check: no model is wildly off in either scenario."""
    for scenario in results.values():
        for average_error, _ in scenario.values():
            assert average_error < 10


def test_decaying_peak_beats_the_formula_alone(results: dict) -> None:
    """Using the history is better than Epley on the last workout, in both scenarios."""
    for scenario in ("to failure", "typical"):
        assert mae(results, scenario, "Decaying peak") < mae(results, scenario, "Epley, last workout")


def test_decaying_peak_is_the_most_accurate_under_typical_training(results: dict) -> None:
    """The reason it is the app's model: lowest error when sets stop short of failure."""
    best = min(results["typical"], key=lambda model: mae(results, "typical", model))

    assert best == "Decaying peak"
    assert mae(results, "typical", "Decaying peak") < 3


def test_weighted_trend_is_the_most_accurate_when_every_set_is_to_failure(results: dict) -> None:
    """The other side of the trade-off: averaging wins when no set holds back."""
    best = min(results["to failure"], key=lambda model: mae(results, "to failure", model))

    assert best == "Weighted trend"


def test_sets_short_of_failure_make_the_averaging_models_estimate_low(results: dict) -> None:
    """Their bias is clearly negative under typical training; the peak's is small."""
    typical = results["typical"]

    assert typical["Epley, last workout"][1] < -3
    assert typical["Weighted trend"][1] < -3
    assert abs(typical["Decaying peak"][1]) < 1.5
