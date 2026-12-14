"""The strength calculations. Only math: no database and no web code.

What it does
    A one-rep max (1RM) is the heaviest weight someone can lift once. It is
    almost never tested directly, so it is estimated from normal sets: someone
    who lifts 100 kg five times can lift more than 100 kg once.

Structure
    Three layers.
    1. Two textbook formulas turn ONE set into an estimated 1RM:
           epley()      1RM = weight × (1 + reps / 30)
           brzycki()    1RM = weight × 36 / (37 − reps)
    2. Two models turn a HISTORY of those estimates into "what is the 1RM
       today?". Both care about time: a recent workout counts more than an
       old one.
           decaying_peak()     the best performance, losing about 1% a week since
           weighted_trend()    a straight line fitted through the history, with
                               recent workouts counting more (weighted regression)
    3. weight_for_reps() turns a 1RM back into a weight to use for a number
       of reps (Epley's formula solved for the weight).
    estimate_one_rep_max() is the one the app calls. It picks the method.

How it connects
    app/strength.py calls estimate_one_rep_max(), epley(), brzycki() and
    weight_for_reps(). app/evaluation.py runs all four models on simulated
    lifters to compare them, and that comparison is why the app uses
    decaying_peak().

What it returns
    Numbers in kilograms. estimate_one_rep_max() also returns the name of the
    method it used. Dates are datetime.date values.
"""

from datetime import date

# The formulas were made for short sets; past about 12 reps they overestimate.
MAX_REPS = 12

# With fewer workouts than this, the estimate is the formula alone.
MIN_SESSIONS = 3

# Decaying peak: strength that is not shown again fades by about 1% per week.
DECAY_PER_DAY = 0.01 / 7

# Weighted trend: a workout this many days old counts half as much as today's.
HALF_LIFE_DAYS = 28

# One point of a history: the day of a workout and the best estimated 1RM in it.
Point = tuple[date, float]


def epley(weight: float, reps: int) -> float:
    """Epley's formula. Returns the estimated 1RM. One rep is the weight itself, nothing to estimate."""
    if reps == 1:
        return weight
    return weight * (1 + reps / 30)


def brzycki(weight: float, reps: int) -> float:
    """Brzycki's formula. Returns the estimated 1RM. (At one rep it gives the weight itself: 36 / 36.)"""
    return weight * 36 / (37 - reps)


def weight_for_reps(one_rep_max: float, reps: int) -> float:
    """The weight a lifter with this 1RM is expected to lift `reps` times.

    This is Epley's formula solved for the weight, so the two agree: a 1RM
    estimated from 100 kg × 5 gives back 100 kg for 5 reps.
    """
    if reps == 1:
        return one_rep_max
    return one_rep_max / (1 + reps / 30)


def decaying_peak(points: list[Point], today: date) -> float:
    """Estimate today's 1RM as the best past performance, faded by time.

    The idea: a 1RM is what you have *shown* you can do, so one bad day does
    not lower it, but strength that is not shown again fades.

    Walk through the workouts from oldest to newest, keeping a "peak". Between
    workouts the peak loses `DECAY_PER_DAY` of its value per day. A workout
    that matches or beats the faded peak becomes the new peak. The answer is
    the last peak, faded up to `today`.

    `points` must be in date order and not empty.
    """
    peak_day, peak = points[0]
    for day, value in points[1:]:
        faded = peak * (1 - DECAY_PER_DAY * (day - peak_day).days)
        if value >= faded:
            peak_day, peak = day, value
    faded_to_today = peak * (1 - DECAY_PER_DAY * (today - peak_day).days)
    return max(0.0, faded_to_today)


def weighted_trend(points: list[Point], today: date) -> float:
    """Estimate the current 1RM from a straight line fitted through the history.

    This is weighted linear regression (weighted least squares). Each workout
    is a point (x = days before the newest workout, y = its estimated 1RM).
    The line is the one with the smallest total squared distance to the
    points, where a point's distance is multiplied by its weight: 1 for a
    workout today, 1/2 for one `HALF_LIFE_DAYS` ago, 1/4 for twice that, ...

    The answer is the line's height at the newest workout. The line is not
    continued past that day: after a long break it would keep climbing, which
    is the opposite of what happens to strength.

    `points` must be in date order and not empty.
    """
    newest_day = points[-1][0]
    xs = [(day - newest_day).days for day, _ in points]  # 0, or negative
    ys = [value for _, value in points]
    weights = [0.5 ** ((today - day).days / HALF_LIFE_DAYS) for day, _ in points]

    total = sum(weights)
    mean_x = sum(w * x for w, x in zip(weights, xs)) / total
    mean_y = sum(w * y for w, y in zip(weights, ys)) / total
    spread_x = sum(w * (x - mean_x) ** 2 for w, x in zip(weights, xs))
    if spread_x == 0:
        # Every workout was on the same day: there is no slope to fit.
        return mean_y
    slope = sum(w * (x - mean_x) * (y - mean_y) for w, x, y in zip(weights, xs, ys)) / spread_x
    # The line passes through (mean_x, mean_y); follow it to x = 0.
    return mean_y + slope * (0 - mean_x)


def estimate_one_rep_max(points: list[Point], today: date) -> tuple[float | None, str]:
    """The app's estimate of today's 1RM, and which method produced it.

    Returns `(estimate, method)` where `method` is
        "none"          no usable sets yet: no estimate
        "formula"       fewer than `MIN_SESSIONS` workouts: Epley's formula on
                        the newest workout, with no adjustment for time
        "personalized"  enough history: the decaying-peak model. In
                        app/evaluation.py it beat the formula in both
                        scenarios and was the most accurate model of all
                        under typical training.
    """
    if not points:
        return None, "none"
    if len(points) < MIN_SESSIONS:
        return points[-1][1], "formula"
    return decaying_peak(points, today), "personalized"
