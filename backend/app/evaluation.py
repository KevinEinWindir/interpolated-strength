"""Tests the strength models on simulated lifters, to see which one is most accurate.

What it does
    Run it with `make evaluate` from the project root
    (or inside backend/: uv run python -m app.evaluation). It prints a table.

    Why simulate? To measure a model's error I need the TRUE 1RM, and for a
    real person that is never known. A simulated lifter has a true 1RM on
    every day (the program decides it), trains twice a week for half a year,
    and logs one top set per workout. Each model only sees the logged sets,
    like it would in the app, and its estimate is compared with the truth.

    Before every workout (from the fourth one on) each model is asked the
    question a weight recommendation needs answered: given the workouts logged
    so far, what is this lifter's 1RM today?

        error = (estimate − true 1RM) / true 1RM
        MAE     mean absolute error: the average size of the error, in percent
        bias    the average error with its sign: negative means too low

Structure
    1. simulate_lifter()    makes up one lifter and half a year of workouts
    2. evaluate()           runs every model on 300 lifters
    3. SCENARIOS            the two cases: every set to failure, and typical training
    4. the part at the bottom prints the table

How it connects
    Uses the formulas and models from app/strength_math.py. Nothing in the app
    calls this file. It only exists to back up which model the app uses.
    tests/test_evaluation.py checks the conclusions below.

What it returns
    evaluate() returns {model name: (MAE %, bias %)}.

Result (300 lifters, seed 2026. `make evaluate` prints it again):

                               to failure          typical training
    model                      MAE     bias        MAE     bias
    Epley, last workout        2.8%    -0.2%       5.0%    -4.1%
    Brzycki, last workout      3.8%    -2.7%       6.9%    -6.5%
    Weighted trend             1.8%    -0.3%       4.4%    -4.2%
    Decaying peak              2.5%    +1.9%       2.4%    -0.6%

Reading it:
  - A set that stops short of failure makes any formula estimate too low. The
    trend averages those low estimates, so it stays about 4% low. The decaying
    peak keeps the best recent day, which is usually a near-maximal set.
  - When every set is all-out there is nothing to correct. The day-to-day
    noise is what matters, and averaging (the trend) wins. The peak then runs
    2% high, because it remembers the lucky days.
  - The decaying peak beats "Epley on the last workout" in both cases, so it
    is the model the app uses (estimate_one_rep_max).

The result depends on what the simulation assumes, most of all on how hard the
sets are, which is why two cases are run. Each assumption is written next to
its number in simulate_lifter().

One limit: the simulated lifters follow an Epley-shaped curve (with their own
number in place of 30), so Epley starts with an advantage over Brzycki. The
Brzycki row shows how far apart the two formulas are on sets under ten reps,
not which one fits real lifters better.
"""

import random
from datetime import date, timedelta

from app.strength_math import (
    MIN_SESSIONS,
    Point,
    brzycki,
    decaying_peak,
    epley,
    weighted_trend,
)

LIFTERS = 300
WEEKS = 26
FIRST_DAY = date(2026, 1, 5)  # a Monday; any date would do

# One logged workout: the day, the top set, and the true 1RM that day (which
# the models never see).
Workout = tuple[date, float, int, float]  # day, weight, reps, true 1RM


def simulate_lifter(rng: random.Random, reps_in_reserve: list[int]) -> list[Workout]:
    """Half a year of one simulated lifter's workouts for one exercise.

    `reps_in_reserve` lists how far from failure a set may stop: [0] means
    every set is an all-out effort; [0, 1, 2, 3] means the lifter usually
    stops with a few reps left, as most gym sets do.
    """
    true_max = rng.uniform(50, 150)  # kg, on the first day
    weekly_gain = rng.uniform(0, 0.008)  # 0% (plateau) to 0.8% stronger per week
    # Epley's formula uses 30 for everyone. People differ: with a higher number
    # this lifter is better at long sets than the formula expects.
    endurance = rng.uniform(26, 34)
    # Half of the lifters take a 4-week break somewhere in the middle and lose
    # 1.5% of their strength per week during it.
    break_start = rng.randint(8, 18) if rng.random() < 0.5 else None

    workouts: list[Workout] = []
    for week in range(WEEKS):
        if break_start is not None and break_start <= week < break_start + 4:
            true_max *= 1 - 0.015
            continue
        true_max *= 1 + weekly_gain
        for weekday in (0, 3):  # Monday and Thursday
            day = FIRST_DAY + timedelta(weeks=week, days=weekday)
            # A good or bad day: strength on the day varies by about ±3%.
            strength_today = true_max * (1 + rng.gauss(0, 0.03))
            reps = rng.choice([3, 5, 6, 8, 10])
            reserve = rng.choice(reps_in_reserve)
            # The weight this lifter could lift (reps + reserve) times today,
            # rounded to what can be loaded on a bar.
            weight = strength_today / (1 + (reps + reserve) / endurance)
            weight = round(weight / 2.5) * 2.5
            workouts.append((day, weight, reps, true_max))
    return workouts


def evaluate(reps_in_reserve: list[int], seed: int = 2026) -> dict[str, tuple[float, float]]:
    """Run every model on `LIFTERS` simulated lifters.

    Returns `{model name: (MAE %, bias %)}`. The same `seed` always gives
    the same lifters, so the numbers can be reproduced.
    """
    rng = random.Random(seed)
    errors: dict[str, list[float]] = {
        "Epley, last workout": [],
        "Brzycki, last workout": [],
        "Weighted trend": [],
        "Decaying peak": [],
    }
    for _ in range(LIFTERS):
        workouts = simulate_lifter(rng, reps_in_reserve)
        for n in range(MIN_SESSIONS, len(workouts)):
            today, _, _, true_max = workouts[n]
            earlier = workouts[:n]  # all a model may see: the workouts before today
            points: list[Point] = [(day, epley(weight, reps)) for day, weight, reps, _ in earlier]
            _, last_weight, last_reps, _ = earlier[-1]
            estimates = {
                "Epley, last workout": epley(last_weight, last_reps),
                "Brzycki, last workout": brzycki(last_weight, last_reps),
                "Weighted trend": weighted_trend(points, today),
                "Decaying peak": decaying_peak(points, today),
            }
            for model, estimate in estimates.items():
                errors[model].append((estimate - true_max) / true_max)

    return {
        model: (
            100 * sum(abs(error) for error in model_errors) / len(model_errors),
            100 * sum(model_errors) / len(model_errors),
        )
        for model, model_errors in errors.items()
    }


SCENARIOS = {
    "Every set to failure (0 reps in reserve)": [0],
    "Typical training (0 to 3 reps in reserve)": [0, 1, 2, 3],
}

if __name__ == "__main__":
    print(f"{LIFTERS} simulated lifters, {WEEKS} weeks, 2 workouts a week\n")
    for title, reps_in_reserve in SCENARIOS.items():
        print(title)
        print(f"  {'model':<24}{'MAE':>8}{'bias':>9}")
        for model, (mae, bias) in evaluate(reps_in_reserve).items():
            print(f"  {model:<24}{mae:>7.1f}%{bias:>+8.1f}%")
        print()
