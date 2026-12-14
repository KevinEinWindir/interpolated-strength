"""Tests for the strength calculations (app/strength_math.py).

These call the functions directly: no database and no HTTP. The numbers can
be checked by hand from the formulas in that file.
"""

from datetime import date, timedelta

import pytest

from app.strength_math import (
    brzycki,
    decaying_peak,
    epley,
    estimate_one_rep_max,
    weight_for_reps,
    weighted_trend,
)

TODAY = date(2026, 12, 1)


def days_ago(days: int) -> date:
    """The date `days` before `TODAY`."""
    return TODAY - timedelta(days=days)


# --- The two formulas ---------------------------------------------------------------


def test_epley() -> None:
    """100 kg × 5: 100 × (1 + 5/30) = 116.67. One rep is the weight itself."""
    assert epley(100, 5) == pytest.approx(116.667, abs=0.001)
    assert epley(100, 1) == 100


def test_brzycki() -> None:
    """100 kg × 5: 100 × 36 / (37 − 5) = 112.5. One rep is the weight itself."""
    assert brzycki(100, 5) == pytest.approx(112.5)
    assert brzycki(100, 1) == pytest.approx(100)


def test_the_two_formulas_cross_at_ten_reps() -> None:
    """They give the same answer at 10 reps; below it Epley is higher, above it Brzycki."""
    assert epley(100, 10) == pytest.approx(brzycki(100, 10))  # both 133.33
    assert epley(100, 5) > brzycki(100, 5)  # 116.67 and 112.5
    assert epley(100, 12) < brzycki(100, 12)  # 140 and 144


@pytest.mark.parametrize("reps", range(1, 13))
def test_weight_for_reps_undoes_epley(reps: int) -> None:
    """A 1RM estimated from 80 kg × reps recommends 80 kg for that many reps."""
    assert weight_for_reps(epley(80, reps), reps) == pytest.approx(80)


def test_contract_example_300_lb_bench_for_eight_reps() -> None:
    """A 300 lb 1RM gives 300 / (1 + 8/30) = 236.8 lb for a set of eight."""
    assert weight_for_reps(300, 8) == pytest.approx(236.84, abs=0.01)


# --- Decaying peak ---------------------------------------------------------------------


def test_decaying_peak_fades_one_percent_per_week() -> None:
    """A 100 kg estimate from today is 100; from four weeks ago it is 96."""
    assert decaying_peak([(TODAY, 100)], TODAY) == pytest.approx(100)
    assert decaying_peak([(days_ago(28), 100)], TODAY) == pytest.approx(96)


def test_one_bad_day_does_not_lower_the_peak() -> None:
    """100 a week ago, then only 90 today: still 99 (the 100, faded one week)."""
    assert decaying_peak([(days_ago(7), 100), (TODAY, 90)], TODAY) == pytest.approx(99)


def test_a_better_workout_becomes_the_new_peak() -> None:
    """100 a week ago, 105 today: the estimate is 105."""
    assert decaying_peak([(days_ago(7), 100), (TODAY, 105)], TODAY) == pytest.approx(105)


def test_a_workout_that_beats_the_faded_peak_replaces_it() -> None:
    """100 ten weeks ago has faded to 90, so 95 today is the new peak."""
    assert decaying_peak([(days_ago(70), 100), (TODAY, 95)], TODAY) == pytest.approx(95)


def test_decaying_peak_never_goes_below_zero() -> None:
    """After three years without the exercise the estimate is 0, not negative."""
    assert decaying_peak([(days_ago(3 * 365), 100)], TODAY) == 0


# --- Weighted trend --------------------------------------------------------------------


def test_trend_of_a_steady_lifter_is_their_level() -> None:
    """Six workouts all at 100: the fitted line is flat at 100."""
    points = [(days_ago(7 * week), 100.0) for week in reversed(range(6))]

    assert weighted_trend(points, TODAY) == pytest.approx(100)


def test_trend_follows_steady_progress_to_the_newest_workout() -> None:
    """One kg more every week: the line goes through every point, ending at 105."""
    points = [(days_ago(7 * (5 - week)), 100.0 + week) for week in range(6)]

    assert weighted_trend(points, TODAY) == pytest.approx(105)


def test_trend_is_moved_less_by_one_bad_day_than_the_newest_workout_is() -> None:
    """Five workouts at 100 and a bad 90 today: the trend stays well above 90."""
    points = [(days_ago(7 * week), 100.0) for week in range(5, 0, -1)] + [(TODAY, 90.0)]

    assert 93 < weighted_trend(points, TODAY) < 100


def test_trend_counts_recent_workouts_more() -> None:
    """90 eight weeks ago, then 100 and 100: the weights are 1/4, 1/2 and 1.

    Worked by hand: weighted means x = −16, y = 98.571; slope = 100 / 728;
    height at the newest workout = 98.571 + 16 × 100 / 728 = 100.77.
    With equal weights the old 90 would tilt the line more, giving 101.67.
    """
    points = [(days_ago(56), 90.0), (days_ago(28), 100.0), (TODAY, 100.0)]

    assert weighted_trend(points, TODAY) == pytest.approx(100.77, abs=0.01)


def test_trend_with_one_workout_or_one_day_is_the_average() -> None:
    """No line can be fitted through one day's points; the mean is returned."""
    assert weighted_trend([(TODAY, 100)], TODAY) == pytest.approx(100)
    assert weighted_trend([(TODAY, 100), (TODAY, 110)], TODAY) == pytest.approx(105)


# --- Choosing the method ----------------------------------------------------------------


def test_no_history_gives_no_estimate() -> None:
    """No workouts at all: no number, and the method says so."""
    assert estimate_one_rep_max([], TODAY) == (None, "none")


def test_little_history_uses_the_formula_on_the_newest_workout() -> None:
    """Two workouts are not a history: the newest one's estimate is used as it is."""
    points = [(days_ago(30), 120.0), (days_ago(20), 100.0)]

    assert estimate_one_rep_max(points, TODAY) == (100.0, "formula")


def test_enough_history_uses_the_decaying_peak() -> None:
    """From the third workout on, the personalized model takes over."""
    points = [(days_ago(14), 120.0), (days_ago(7), 100.0), (TODAY, 110.0)]

    estimate, method = estimate_one_rep_max(points, TODAY)

    assert method == "personalized"
    assert estimate == pytest.approx(decaying_peak(points, TODAY))
    assert estimate == pytest.approx(120 * 0.98)  # the 120, faded two weeks
