// The workout being logged right now, shared with the screens through React context.
// I keep it in memory on the phone and send it to the backend once, when Finish is tapped.
import { createContext, type ReactNode, useContext, useState } from "react";

import {
  createWorkout,
  type ExerciseSummary,
  fetchExerciseHistory,
  fetchStrength,
  type LoggedSet,
  type NewWorkout,
  type TemplateExercise,
  type WorkoutDetail,
} from "@/api";
import { useAuth } from "@/auth";
import { workoutNameFor } from "@/format";
import { toKg } from "@/units";

// One set row while logging. The values are text because they come from text inputs.
export type DraftSet = {
  // Typed in the user's unit (lb or kg), which is why lb/kg can't be switched mid-workout.
  weight: string;
  reps: string;
  isWarmup: boolean;
  isDone: boolean; // checked off, so it gets saved
};

export type DraftExercise = {
  key: string; // unique in this workout (the same exercise can be added twice)
  exercise: Pick<ExerciseSummary, "id" | "name">;
  sets: DraftSet[];
  // The program day's plan, if the workout was started from one.
  target?: { sets: number; reps: number };
  // Sets from the last workout with this exercise. null = never logged, undefined = still loading.
  previous?: LoggedSet[] | null;
  // The backend's recommended weight for the planned reps.
  suggestedKg?: number | null;
};

export type ActiveWorkout = {
  name: string;
  startedAt: Date;
  exercises: DraftExercise[];
  // The program and day (0 = Day 1) it was started from. null for an empty workout.
  program: { id: number; day: number } | null;
};

// One day of a program, to start a workout from.
export type WorkoutPlan = {
  programId: number;
  day: number; // position in the program: 0 = Day 1
  name: string; // the day's name, which becomes the workout's name
  exercises: TemplateExercise[];
};

type ActiveWorkoutContextValue = {
  workout: ActiveWorkout | null;
  // Starts an empty workout, or one filled in from a program day.
  start: (plan?: WorkoutPlan) => void;
  addExercise: (exercise: Pick<ExerciseSummary, "id" | "name">) => void;
  removeExercise: (key: string) => void;
  addSet: (key: string) => void;
  updateSet: (key: string, index: number, changes: Partial<DraftSet>) => void;
  // Saves to the backend. Throws if no set is checked off.
  finish: () => Promise<WorkoutDetail>;
  discard: () => void;
};

const ActiveWorkoutContext = createContext<ActiveWorkoutContextValue | null>(null);

// A set can be checked off once its weight and reps are valid numbers.
export function isSetComplete(set: DraftSet): boolean {
  const weight = Number(set.weight);
  const reps = Number(set.reps);
  return set.weight.trim() !== "" && weight >= 0 && Number.isInteger(reps) && reps >= 1;
}

const emptySet: DraftSet = { weight: "", reps: "", isWarmup: false, isDone: false };

let nextKey = 0;

// This sits inside the logged-in part of the app (app/(app)/_layout.tsx), so signing
// out throws away an unfinished workout. Closing the app does too.
export function ActiveWorkoutProvider({ children }: { children: ReactNode }) {
  const { token, user } = useAuth();
  const [workout, setWorkout] = useState<ActiveWorkout | null>(null);

  // Changes one exercise. State is replaced with a copy, never edited in place.
  function updateExercise(key: string, change: (exercise: DraftExercise) => DraftExercise) {
    setWorkout((current) =>
      current === null
        ? current
        : {
            ...current,
            exercises: current.exercises.map((exercise) =>
              exercise.key === key ? change(exercise) : exercise,
            ),
          },
    );
  }

  function start(plan?: WorkoutPlan) {
    const now = new Date();
    setWorkout({
      name: plan?.name ?? workoutNameFor(now),
      startedAt: now,
      exercises: [],
      program: plan ? { id: plan.programId, day: plan.day } : null,
    });
    // The program day is only copied in, one empty row per planned set. The program stays as is.
    plan?.exercises.forEach((planned) =>
      addExercise(
        { id: planned.exercise_id, name: planned.exercise_name },
        { sets: planned.target_sets, reps: planned.target_reps },
      ),
    );
  }

  function addExercise(
    exercise: Pick<ExerciseSummary, "id" | "name">,
    target?: DraftExercise["target"],
  ) {
    const key = String(nextKey++);
    // One empty set row, or as many as the program day plans.
    const sets = Array.from({ length: target?.sets ?? 1 }, () => ({ ...emptySet }));
    setWorkout((current) =>
      current === null
        ? current
        : { ...current, exercises: [...current.exercises, { key, exercise, sets, target }] },
    );
    // Look up last time's sets in the background.
    if (token) {
      fetchExerciseHistory(token, exercise.id, 1)
        .then((history) => updateExercise(key, (e) => ({ ...e, previous: history[0]?.sets ?? null })))
        .catch(() => updateExercise(key, (e) => ({ ...e, previous: null })));
    }
    // From a program day: ask the backend what weight to use. The estimate only
    // covers up to 12 reps. If the request fails there is just no suggestion.
    if (token && target && target.reps <= 12) {
      fetchStrength(token, exercise.id, target.reps)
        .then((strength) =>
          updateExercise(key, (e) => ({ ...e, suggestedKg: strength.recommended_weight_kg })),
        )
        .catch(() => {});
    }
  }

  function removeExercise(key: string) {
    setWorkout((current) =>
      current === null
        ? current
        : { ...current, exercises: current.exercises.filter((e) => e.key !== key) },
    );
  }

  // The new set copies the last set's weight and reps.
  function addSet(key: string) {
    updateExercise(key, (exercise) => {
      const last = exercise.sets[exercise.sets.length - 1];
      const copy: DraftSet = last
        ? { weight: last.weight, reps: last.reps, isWarmup: false, isDone: false }
        : { ...emptySet };
      return { ...exercise, sets: [...exercise.sets, copy] };
    });
  }

  function updateSet(key: string, index: number, changes: Partial<DraftSet>) {
    updateExercise(key, (exercise) => ({
      ...exercise,
      sets: exercise.sets.map((set, i) => (i === index ? { ...set, ...changes } : set)),
    }));
  }

  async function finish(): Promise<WorkoutDetail> {
    if (workout === null || token === null || user === null) {
      throw new Error("There is no workout in progress.");
    }
    // Keep only the checked-off sets, converted to kg. Drop exercises with none.
    const exercises = workout.exercises
      .map((exercise) => ({
        exercise_id: exercise.exercise.id,
        sets: exercise.sets
          .filter((set) => set.isDone && isSetComplete(set))
          .map((set) => ({
            weight_kg: toKg(Number(set.weight), user.unit_system),
            reps: Number(set.reps),
            is_warmup: set.isWarmup,
          })),
      }))
      .filter((exercise) => exercise.sets.length > 0);

    if (exercises.length === 0) throw new Error("Check off at least one set before finishing.");

    const body: NewWorkout = {
      name: workout.name,
      started_at: workout.startedAt.toISOString(),
      finished_at: new Date().toISOString(),
      exercises,
      program_id: workout.program?.id ?? null,
      program_day: workout.program?.day ?? null,
    };
    const saved = await createWorkout(token, body);
    setWorkout(null); // only cleared once the backend has accepted it
    return saved;
  }

  const value: ActiveWorkoutContextValue = {
    workout,
    start,
    addExercise,
    removeExercise,
    addSet,
    updateSet,
    finish,
    discard: () => setWorkout(null),
  };
  return <ActiveWorkoutContext.Provider value={value}>{children}</ActiveWorkoutContext.Provider>;
}

export function useActiveWorkout(): ActiveWorkoutContextValue {
  const value = useContext(ActiveWorkoutContext);
  if (value === null) throw new Error("useActiveWorkout() must be used inside <ActiveWorkoutProvider>");
  return value;
}
