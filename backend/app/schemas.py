"""The shape of every JSON body the API takes in and sends back (Pydantic models).

What it does
    Each class is one JSON shape. FastAPI uses them to
      - check what the app sends: a missing or wrong field is rejected with a
        422 before my code runs (the backend validation the contract asks for)
      - build each response from only the fields listed here, so a column like
        password_hash can't be sent by accident
      - fill in the docs page at http://localhost:8000/docs

Structure
    Grouped by the file that uses them, in this order:
        accounts       RegisterRequest, LoginRequest, UserResponse,
                       UpdateMeRequest, SessionResponse
        exercises      ExerciseSummary, ExerciseDetail
        workouts       SetIn, WorkoutExerciseIn, WorkoutIn
                       SetOut, WorkoutExerciseOut, WorkoutSummary,
                       WorkoutDetail, ExerciseHistoryEntry
        programs       TemplateExerciseIn, TemplateIn, ProgramIn
                       TemplateExerciseOut, TemplateOut, ProgramSummary,
                       ProgramDetail
        connections    PublicUser
        shares         ShareIn, ShareCreated, ShareSummary, ShareDetail
        strength       StrengthSet, StrengthEstimate
    A name ending in "In" or "Request" is a body the app sends. Everything
    else is a response.

How it connects
    Every endpoint file imports its classes from here. The phone app has the
    same shapes written in TypeScript in mobile/src/api.ts, and the two have to
    match. The number limits (reps 1 to 100, weight 0 to 1000 kg, ...) are the
    same as the CHECK rules in schema.sql.

What it returns
    Nothing by itself. These are only definitions.

Every weight is in kilograms. The app converts to and from pounds.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class RegisterRequest(BaseModel):
    """Body of `POST /auth/register`."""

    # A basic shape check: something@something.something, no spaces.
    email: str = Field(
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
        examples=["kevin@example.com"],
    )
    # Same rule as the CHECK constraint in schema.sql (stored lowercase).
    username: str = Field(pattern=r"^[A-Za-z0-9_]{3,20}$", examples=["kevin_b"])
    # Password rules: at least 8 characters, plus an uppercase
    # letter, a lowercase letter and a number (checked by the validator below).
    # The upper limit stops someone from making the server hash an enormous string.
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_has_upper_lower_and_number(cls, password: str) -> str:
        """Require an uppercase letter, a lowercase letter, and a number.

        Pydantic runs this after the length check above. Raising `ValueError`
        turns into a 422 response whose message lists what is missing.
        """
        missing = []
        if not any(character.isupper() for character in password):
            missing.append("an uppercase letter")
        if not any(character.islower() for character in password):
            missing.append("a lowercase letter")
        if not any(character.isdigit() for character in password):
            missing.append("a number")
        if missing:
            raise ValueError("Password needs " + ", ".join(missing) + ".")
        return password


class LoginRequest(BaseModel):
    """Body of `POST /auth/login`."""

    email: str
    password: str


# How the app shows weights: pounds ("imperial") or kilograms ("metric").
UnitSystem = Literal["imperial", "metric"]


class UserResponse(BaseModel):
    """A user's account, as the logged-in user sees it."""

    id: int
    email: str
    username: str
    unit_system: UnitSystem
    created_at: datetime


class UpdateMeRequest(BaseModel):
    """Body of `PATCH /me`: the one setting a user can change.

    Anything else sent along (an id, an email) is not a field of this class,
    so Pydantic drops it before the endpoint runs.
    """

    unit_system: UnitSystem


class SessionResponse(BaseModel):
    """Returned by register and login: the new session token and its user.

    The app stores `token` and sends it with every later request as
    `Authorization: Bearer <token>`.
    """

    token: str
    user: UserResponse


# --- Exercises (app/exercises.py) -----------------------------------------------

MuscleGroup = Literal["Chest", "Back", "Shoulders", "Arms", "Legs", "Core"]


class ExerciseSummary(BaseModel):
    """One exercise in the catalog list."""

    id: int
    name: str
    muscle_group: MuscleGroup
    equipment: str


class ExerciseDetail(ExerciseSummary):
    """Everything about one exercise (its detail screen)."""

    primary_muscles: list[str]
    secondary_muscles: list[str]
    mechanics: Literal["compound", "isolation"]
    setup: str
    cues: list[str]


# --- Sets and workouts (app/workouts.py) ---------------------------------------


class SetIn(BaseModel):
    """One set sent by the app when a workout is saved.

    Weight is always in kilograms; the app converts from pounds if needed.
    The limits match the CHECK constraints on `set_entries` in schema.sql.
    """

    weight_kg: float = Field(ge=0, le=1000)  # 0 = bodyweight only
    reps: int = Field(ge=1, le=100)
    is_warmup: bool = False


class WorkoutExerciseIn(BaseModel):
    """One exercise of a workout being saved, with its sets in order."""

    exercise_id: int
    sets: list[SetIn] = Field(min_length=1, max_length=50)


class WorkoutIn(BaseModel):
    """Body of `POST /workouts`: a finished workout, saved all at once."""

    # Trim spaces from text fields first, so a name of "   " counts as empty.
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=60, examples=["Evening Workout"])
    started_at: datetime
    finished_at: datetime
    exercises: list[WorkoutExerciseIn] = Field(min_length=1, max_length=30)
    # Only sent when the workout was started from a program: the program's id
    # and the position of the day that was done (0 = Day 1). Saving the workout
    # then moves that program on to its next day (advance_program in
    # app/programs.py). The workout itself keeps no link to the program.
    program_id: int | None = None
    program_day: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def finished_after_started(self) -> "WorkoutIn":
        """A workout cannot end before it starts."""
        if self.finished_at < self.started_at:
            raise ValueError("finished_at must not be before started_at.")
        return self


class SetOut(BaseModel):
    """One logged set, as stored."""

    position: int
    weight_kg: float
    reps: int
    is_warmup: bool


class WorkoutExerciseOut(BaseModel):
    """One exercise within a saved workout."""

    exercise_id: int
    exercise_name: str
    position: int
    sets: list[SetOut]


class WorkoutSummary(BaseModel):
    """One row of a workout history list.

    `total_volume_kg` is the sum of weight × reps over working sets
    (warm-ups excluded).
    """

    id: int
    name: str
    started_at: datetime
    finished_at: datetime
    exercise_count: int
    set_count: int
    total_volume_kg: float


class WorkoutDetail(BaseModel):
    """A saved workout with every exercise and set (its detail screen)."""

    id: int
    name: str
    started_at: datetime
    finished_at: datetime
    exercises: list[WorkoutExerciseOut]


class ExerciseHistoryEntry(BaseModel):
    """The sets of one exercise from one past workout (exercise history)."""

    workout_id: int
    workout_name: str
    started_at: datetime
    sets: list[SetOut]


# --- Programs and their days (app/programs.py) ----------------------------------


class TemplateExerciseIn(BaseModel):
    """One exercise of a day being saved, with the plan for it (e.g. 3 sets of 8).

    The limits match the CHECK constraints on `template_exercises` in schema.sql.
    """

    exercise_id: int
    target_sets: int = Field(ge=1, le=10)
    target_reps: int = Field(ge=1, le=100)


class TemplateIn(BaseModel):
    """One day of a program being saved: a workout template such as "Upper A"."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=60, examples=["Upper A"])
    exercises: list[TemplateExerciseIn] = Field(min_length=1, max_length=30)


class ProgramIn(BaseModel):
    """Body of `POST /programs` and `PUT /programs/{id}`: a whole program."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=60, examples=["Four-Day Program"])
    # In order: the first is Day 1, the second Day 2, ...
    days: list[TemplateIn] = Field(min_length=1, max_length=14)


class TemplateExerciseOut(BaseModel):
    """One exercise of a saved day, with its name for display."""

    exercise_id: int
    exercise_name: str
    target_sets: int
    target_reps: int


class TemplateOut(BaseModel):
    """One day of a saved program: its name and its exercises in order."""

    name: str
    exercises: list[TemplateExerciseOut]


class ProgramSummary(BaseModel):
    """One row of the program list."""

    id: int
    name: str
    day_count: int
    is_active: bool


class ProgramDetail(BaseModel):
    """A program with its days in order (the first is Day 1)."""

    id: int
    name: str
    # Whether this is the program the user is following now (at most one is).
    is_active: bool
    # Position in `days` of the day to do next: 0 is Day 1.
    next_day: int
    days: list[TemplateOut]


# --- Connections (app/connections.py) --------------------------------------------


class PublicUser(BaseModel):
    """Another user, as anyone may see them: the username only, never the email."""

    id: int
    username: str
    # Whether the logged-in user follows this user.
    is_following: bool


# --- Shares (app/shares.py) -------------------------------------------------------


class ShareIn(BaseModel):
    """Body of `POST /programs/{id}/shares`: who to share the program with."""

    recipient_id: int


class ShareCreated(BaseModel):
    """Returned when a program has been shared."""

    id: int


class ShareSummary(BaseModel):
    """One program someone shared with the logged-in user (a row of their inbox)."""

    id: int
    program_name: str
    sender_username: str
    day_count: int
    created_at: datetime


class ShareDetail(BaseModel):
    """A shared program, as its recipient may view it before importing it."""

    id: int
    program_name: str
    sender_username: str
    created_at: datetime
    days: list[TemplateOut]


# --- Strength (app/strength.py) ---------------------------------------------------


class StrengthSet(BaseModel):
    """The best set of the newest workout: what the two formulas are applied to."""

    weight_kg: float
    reps: int
    performed_at: datetime


class StrengthEstimate(BaseModel):
    """The user's estimated one-rep max (1RM) on an exercise, and a weight to use.

    Every weight is in kilograms. The numbers are `None` when the user has
    no usable sets of the exercise yet (`method` is then "none").
    """

    # How many workouts contain a usable set of this exercise.
    session_count: int
    # "formula": too little history, Epley's formula on the newest workout.
    # "personalized": the time-aware model over the whole history.
    method: Literal["none", "formula", "personalized"]
    estimated_1rm_kg: float | None
    latest_set: StrengthSet | None
    epley_1rm_kg: float | None
    brzycki_1rm_kg: float | None
    # The weight for `target_reps` reps. An estimate, not a guarantee.
    target_reps: int
    recommended_weight_kg: float | None
