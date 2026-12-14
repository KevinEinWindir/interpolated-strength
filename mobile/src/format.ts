// Turns dates, durations and labels into text for the screen.
// Dates come from the backend as ISO text, like "2026-10-15T18:42:00Z".

// Seconds as a clock: "4:05" or "1:02:09".
export function formatClock(totalSeconds: number): string {
  const seconds = Math.max(0, Math.floor(totalSeconds));
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  const ss = String(s).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${ss}` : `${m}:${ss}`;
}

export function formatDuration(startedAt: string, finishedAt: string): string {
  return formatClock((Date.parse(finishedAt) - Date.parse(startedAt)) / 1000);
}

// "Today", "Yesterday", or a date like "Mon, Oct 13".
export function formatRelativeDay(iso: string): string {
  const date = new Date(iso);
  const startOfToday = new Date();
  startOfToday.setHours(0, 0, 0, 0);
  const dayMs = 24 * 60 * 60 * 1000;
  if (date.getTime() >= startOfToday.getTime()) return "Today";
  if (date.getTime() >= startOfToday.getTime() - dayMs) return "Yesterday";
  return date.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
}

// Like "Wednesday, October 15, 2026 at 6:42 PM".
export function formatFullDate(iso: string): string {
  const date = new Date(iso);
  const day = date.toLocaleDateString(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  });
  const time = date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  return `${day} at ${time}`;
}

// Like "October 2026", for the section headers of the history list.
export function formatMonthYear(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { month: "long", year: "numeric" });
}

// Default workout name from the time it started.
export function workoutNameFor(date: Date): string {
  const hour = date.getHours();
  if (hour < 12) return "Morning Workout";
  if (hour < 17) return "Afternoon Workout";
  return "Evening Workout";
}

// "1 exercise", "5 exercises".
export function plural(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

// Labels from the exercise data file: "ez_bar" becomes "EZ Bar".
export function formatLabel(raw: string): string {
  return raw
    .split("_")
    .map((word) => (word === "ez" ? "EZ" : word.charAt(0).toUpperCase() + word.slice(1)))
    .join(" ");
}
