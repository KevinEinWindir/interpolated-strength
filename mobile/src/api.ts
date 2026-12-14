// Every call to the backend goes through apiRequest in this file.
// The types match the backend's responses in backend/app/schemas.py.
import { API_URL } from "@/config";

export type User = {
  id: number;
  email: string;
  username: string;
  unit_system: "imperial" | "metric";
  created_at: string; // date and time as text, like "2026-10-15T00:42:36-04:00"
};

// What login and register send back.
export type Session = {
  token: string;
  user: User;
};

// A failed call. status is the HTTP status code, or 0 if the server could not be reached.
export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

type RequestOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown; // sent as JSON
  token?: string | null; // sent as "Authorization: Bearer <token>"
};

// Call the backend at path (like "/me") and return the JSON it sends back.
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.token) headers["Authorization"] = `Bearer ${options.token}`;

  let response: Response;
  try {
    response = await fetch(API_URL + path, {
      method: options.method ?? "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    // fetch itself only fails when no answer came back at all.
    throw new ApiError(0, "Can't reach the server. Is the backend running?");
  }

  // 204 No Content (e.g. logout) has no body to read.
  if (response.status === 204) return undefined as T;

  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, readableError(data));
  return data as T;
}

// Turn the backend's error into one sentence. FastAPI sends {"detail": "text"},
// or for a 422 validation error {"detail": [{"msg": "Value error, ..."}]}.
function readableError(data: unknown): string {
  if (typeof data === "object" && data !== null && "detail" in data) {
    const detail = data.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && typeof detail[0]?.msg === "string") {
      return detail[0].msg.replace(/^Value error, /, "");
    }
  }
  return "Something went wrong. Please try again.";
}

// The text to show for anything a call threw.
export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

// --- Account (backend/app/auth.py) ---

export function login(email: string, password: string): Promise<Session> {
  return apiRequest<Session>("/auth/login", { method: "POST", body: { email, password } });
}

export function register(email: string, username: string, password: string): Promise<Session> {
  return apiRequest<Session>("/auth/register", {
    method: "POST",
    body: { email, username, password },
  });
}

export function logout(token: string): Promise<void> {
  return apiRequest<void>("/auth/logout", { method: "POST", token });
}

export function fetchMe(token: string): Promise<User> {
  return apiRequest<User>("/me", { token });
}

// Save lb or kg for the account. The backend sends back the updated account.
export function updateUnitSystem(token: string, unitSystem: User["unit_system"]): Promise<User> {
  return apiRequest<User>("/me", { method: "PATCH", token, body: { unit_system: unitSystem } });
}

// --- Exercises (backend/app/exercises.py) ---

// The six groups the exercise list can be filtered by.
export const MUSCLE_GROUPS = ["Chest", "Back", "Shoulders", "Arms", "Legs", "Core"] as const;
export type MuscleGroup = (typeof MUSCLE_GROUPS)[number];

export type ExerciseSummary = {
  id: number;
  name: string;
  muscle_group: MuscleGroup;
  equipment: string; // like "ez_bar", shown with formatLabel()
};

export type ExerciseDetail = ExerciseSummary & {
  primary_muscles: string[];
  secondary_muscles: string[];
  mechanics: "compound" | "isolation";
  setup: string;
  cues: string[];
};

// One logged set. Weights are always in kg.
export type LoggedSet = {
  position: number;
  weight_kg: number;
  reps: number;
  is_warmup: boolean;
};

// The sets of one exercise from one past workout.
export type ExerciseHistoryEntry = {
  workout_id: number;
  workout_name: string;
  started_at: string;
  sets: LoggedSet[];
};

export function fetchExercises(token: string): Promise<ExerciseSummary[]> {
  return apiRequest<ExerciseSummary[]>("/exercises", { token });
}

export function fetchExercise(token: string, id: number): Promise<ExerciseDetail> {
  return apiRequest<ExerciseDetail>(`/exercises/${id}`, { token });
}

// Newest workout first.
export function fetchExerciseHistory(
  token: string,
  id: number,
  limit = 20,
): Promise<ExerciseHistoryEntry[]> {
  return apiRequest<ExerciseHistoryEntry[]>(`/exercises/${id}/history?limit=${limit}`, { token });
}

// --- Workouts (backend/app/workouts.py) ---

// One row of the history list.
export type WorkoutSummary = {
  id: number;
  name: string;
  started_at: string;
  finished_at: string;
  exercise_count: number;
  set_count: number;
  total_volume_kg: number; // working sets only
};

export type WorkoutDetail = {
  id: number;
  name: string;
  started_at: string;
  finished_at: string;
  exercises: {
    exercise_id: number;
    exercise_name: string;
    position: number;
    sets: LoggedSet[];
  }[];
};

// What the app sends when a workout is finished.
export type NewWorkout = {
  name: string;
  started_at: string;
  finished_at: string;
  exercises: {
    exercise_id: number;
    sets: { weight_kg: number; reps: number; is_warmup: boolean }[];
  }[];
  // Only set when the workout was started from a program day (0 = Day 1).
  // The backend uses them to move the program on to its next day.
  program_id: number | null;
  program_day: number | null;
};

export function createWorkout(token: string, workout: NewWorkout): Promise<WorkoutDetail> {
  return apiRequest<WorkoutDetail>("/workouts", { method: "POST", body: workout, token });
}

// Newest first.
export function fetchWorkouts(token: string, limit = 20): Promise<WorkoutSummary[]> {
  return apiRequest<WorkoutSummary[]>(`/workouts?limit=${limit}`, { token });
}

export function fetchWorkout(token: string, id: number): Promise<WorkoutDetail> {
  return apiRequest<WorkoutDetail>(`/workouts/${id}`, { token });
}

export function deleteWorkout(token: string, id: number): Promise<void> {
  return apiRequest<void>(`/workouts/${id}`, { method: "DELETE", token });
}

// --- Programs (backend/app/programs.py) ---

// One exercise of a program day with its plan, like 3 sets of 8.
export type TemplateExercise = {
  exercise_id: number;
  exercise_name: string;
  target_sets: number;
  target_reps: number;
};

// One day of a program, like "Upper A".
export type ProgramDay = { name: string; exercises: TemplateExercise[] };

export type ProgramSummary = { id: number; name: string; day_count: number; is_active: boolean };

export type ProgramDetail = {
  id: number;
  name: string;
  is_active: boolean; // the program the Train tab shows (only one at a time)
  next_day: number; // position in `days` of the day to do next (0 = Day 1)
  days: ProgramDay[];
};

// What the app sends to create or replace a program.
export type ProgramInput = {
  name: string;
  days: {
    name: string;
    exercises: { exercise_id: number; target_sets: number; target_reps: number }[];
  }[];
};

export function fetchPrograms(token: string): Promise<ProgramSummary[]> {
  return apiRequest<ProgramSummary[]>("/programs", { token });
}

export function fetchProgram(token: string, id: number): Promise<ProgramDetail> {
  return apiRequest<ProgramDetail>(`/programs/${id}`, { token });
}

// Creates a program, or replaces an existing one when an id is given.
export function saveProgram(
  token: string,
  program: ProgramInput,
  id?: number,
): Promise<ProgramDetail> {
  return id === undefined
    ? apiRequest<ProgramDetail>("/programs", { method: "POST", body: program, token })
    : apiRequest<ProgramDetail>(`/programs/${id}`, { method: "PUT", body: program, token });
}

export function deleteProgram(token: string, id: number): Promise<void> {
  return apiRequest<void>(`/programs/${id}`, { method: "DELETE", token });
}

// Only one program can be active, so turning one on turns the other one off.
export function setProgramActive(token: string, id: number, isActive: boolean): Promise<void> {
  return apiRequest<void>(`/programs/${id}/active`, { method: isActive ? "PUT" : "DELETE", token });
}

// --- Connections (backend/app/connections.py) ---

// Another user the way everyone sees them (no email).
export type PublicUser = {
  id: number;
  username: string;
  is_following: boolean; // whether the logged-in user follows them
};

// Other users whose username starts with text.
export function searchUsers(token: string, text: string): Promise<PublicUser[]> {
  return apiRequest<PublicUser[]>(`/users?search=${encodeURIComponent(text)}`, { token });
}

export function fetchFollowing(token: string): Promise<PublicUser[]> {
  return apiRequest<PublicUser[]>("/following", { token });
}

// Followers are the people the user can share a program with.
export function fetchFollowers(token: string): Promise<PublicUser[]> {
  return apiRequest<PublicUser[]>("/followers", { token });
}

export function followUser(token: string, userId: number): Promise<void> {
  return apiRequest<void>(`/following/${userId}`, { method: "PUT", token });
}

export function unfollowUser(token: string, userId: number): Promise<void> {
  return apiRequest<void>(`/following/${userId}`, { method: "DELETE", token });
}

// --- Shared programs (backend/app/shares.py) ---

// One program someone shared with the user.
export type ShareSummary = {
  id: number;
  program_name: string;
  sender_username: string;
  day_count: number;
  created_at: string;
};

// A shared program's days, to look at before importing it.
export type ShareDetail = {
  id: number;
  program_name: string;
  sender_username: string;
  created_at: string;
  days: ProgramDay[];
};

// Send one of the user's programs to one of their followers.
export function shareProgram(
  token: string,
  programId: number,
  recipientId: number,
): Promise<{ id: number }> {
  return apiRequest<{ id: number }>(`/programs/${programId}/shares`, {
    method: "POST",
    body: { recipient_id: recipientId },
    token,
  });
}

// Shared programs that were not imported or dismissed yet.
export function fetchShares(token: string): Promise<ShareSummary[]> {
  return apiRequest<ShareSummary[]>("/shares", { token });
}

export function fetchShare(token: string, id: number): Promise<ShareDetail> {
  return apiRequest<ShareDetail>(`/shares/${id}`, { token });
}

// Saves the user's own copy of a shared program and returns it.
export function importShare(token: string, id: number): Promise<ProgramDetail> {
  return apiRequest<ProgramDetail>(`/shares/${id}/import`, { method: "POST", token });
}

export function dismissShare(token: string, id: number): Promise<void> {
  return apiRequest<void>(`/shares/${id}`, { method: "DELETE", token });
}

// --- Strength (backend/app/strength.py) ---

// The backend's estimated one-rep max (1RM) and recommended weight, in kg.
export type StrengthEstimate = {
  session_count: number; // workouts with a usable set of this exercise
  // "formula" = not enough history yet, so Epley's formula on the newest workout.
  // "personalized" = the time-aware model over the whole history.
  method: "none" | "formula" | "personalized";
  estimated_1rm_kg: number | null; // null when method is "none"
  latest_set: { weight_kg: number; reps: number; performed_at: string } | null;
  epley_1rm_kg: number | null;
  brzycki_1rm_kg: number | null;
  target_reps: number;
  recommended_weight_kg: number | null;
};

// Estimated 1RM on an exercise and the weight to use for that many reps (1 to 12).
export function fetchStrength(token: string, id: number, reps: number): Promise<StrengthEstimate> {
  return apiRequest<StrengthEstimate>(`/exercises/${id}/strength?reps=${reps}`, { token });
}
