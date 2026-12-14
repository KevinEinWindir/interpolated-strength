// Train tab, the home screen. The top card is the next thing to do: resume a
// workout, start the next day of the active program, or go pick a program.
// Recent workouts are listed under it.
import { router, useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";

import { useActiveWorkout } from "@/activeWorkout";
import {
  fetchProgram,
  fetchPrograms,
  fetchWorkouts,
  type ProgramDetail,
  type WorkoutSummary,
  errorMessage,
} from "@/api";
import { useAuth } from "@/auth";
import { AppButton } from "@/components/AppButton";
import { Card } from "@/components/Card";
import { EmptyState } from "@/components/EmptyState";
import { Screen } from "@/components/Screen";
import { SectionHeader } from "@/components/SectionHeader";
import { WorkoutRow } from "@/components/WorkoutRow";
import { colors, spacing, typography } from "@/theme";

// How many recent workouts to show.
const RECENT_COUNT = 5;

export default function TrainScreen() {
  const { token, user } = useAuth();
  const { workout, start } = useActiveWorkout();
  const [recent, setRecent] = useState<WorkoutSummary[] | null>(null); // null = loading
  // The active program with its days. null when there isn't one.
  const [program, setProgram] = useState<ProgramDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    if (token === null) return;
    setError(null);
    try {
      // Send both requests at the same time.
      const [workouts, programs] = await Promise.all([
        fetchWorkouts(token, RECENT_COUNT),
        fetchPrograms(token),
      ]);
      // The list only says which program is active. Its days take one more request.
      const active = programs.find((item) => item.is_active);
      setProgram(active ? await fetchProgram(token, active.id) : null);
      setRecent(workouts);
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  // Reload every time the tab comes into view, like right after finishing a workout.
  useFocusEffect(
    useCallback(() => {
      load();
    }, [token]),
  );

  if (user === null) return null;

  // The day to do next (0 = Day 1). The backend keeps next_day in range, so the
  // length check is only a safety net.
  const dayIndex = program && program.next_day < program.days.length ? program.next_day : 0;
  const day = program?.days[dayIndex];

  function startProgramDay() {
    if (program === null || day === undefined) return;
    start({ programId: program.id, day: dayIndex, name: day.name, exercises: day.exercises });
    router.push("/active-workout");
  }

  function startEmpty() {
    start();
    router.push("/active-workout");
  }

  return (
    <Screen title="Train">
      {workout !== null ? (
        <Card style={styles.hero}>
          <Text style={styles.heroTitle}>Workout in progress</Text>
          <Text style={styles.heroText}>
            {workout.name} · {workout.exercises.length} exercises
          </Text>
          <AppButton title="Resume Workout" onPress={() => router.push("/active-workout")} />
        </Card>
      ) : recent === null && error === null ? (
        <ActivityIndicator color={colors.accent} />
      ) : program !== null && day !== undefined ? (
        <>
          <Card style={styles.hero}>
            <Text style={styles.label}>
              {program.name.toUpperCase()} · DAY {dayIndex + 1} OF {program.days.length}
            </Text>
            <Text style={styles.dayName}>{day.name}</Text>
            <View style={styles.exercises}>
              {day.exercises.map((exercise, index) => (
                <View key={index} style={styles.row}>
                  <Text style={styles.exerciseName}>{exercise.exercise_name}</Text>
                  <Text style={styles.target}>
                    {exercise.target_sets} × {exercise.target_reps}
                  </Text>
                </View>
              ))}
            </View>
            <AppButton title="Start Workout" onPress={startProgramDay} />
          </Card>
          <AppButton title="Start an Empty Workout" kind="ghost" onPress={startEmpty} />
        </>
      ) : (
        <>
          <Card style={styles.hero}>
            <Text style={styles.heroTitle}>No active program</Text>
            <Text style={styles.heroText}>
              Create a program on the Programs tab, or open one, and set it as active. Its next
              workout day then shows here.
            </Text>
            <AppButton title="Go to Programs" onPress={() => router.navigate("/programs")} />
          </Card>
          <AppButton title="Start an Empty Workout" kind="secondary" onPress={startEmpty} />
        </>
      )}

      <SectionHeader
        title="Recent"
        actionTitle={recent && recent.length > 0 ? "See all" : undefined}
        onAction={() => router.push("/history")}
      />

      {error !== null ? (
        <Card>
          <EmptyState
            icon="exclamationmark.triangle"
            title="Couldn't load your workouts"
            message={error}
            actionTitle="Try Again"
            onAction={load}
          />
        </Card>
      ) : recent === null ? (
        <ActivityIndicator color={colors.accent} />
      ) : recent.length === 0 ? (
        <Card>
          <EmptyState
            icon="figure.strengthtraining.traditional"
            title="Start your first workout"
            message="Finish a session and it'll show up here."
          />
        </Card>
      ) : (
        <Card>
          {recent.map((item, index) => (
            <View key={item.id}>
              {index > 0 ? <View style={styles.separator} /> : null}
              <WorkoutRow
                workout={item}
                unit={user.unit_system}
                onPress={() => router.push(`/workout/${item.id}`)}
              />
            </View>
          ))}
        </Card>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  hero: { padding: spacing.lg, gap: spacing.md },
  heroTitle: { ...typography.title3, color: colors.textPrimary },
  heroText: { ...typography.callout, color: colors.textSecondary },
  label: { ...typography.caption, color: colors.accent, letterSpacing: 1 },
  dayName: { ...typography.title, color: colors.textPrimary },
  exercises: { gap: spacing.sm },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  exerciseName: { ...typography.callout, color: colors.textSecondary, flex: 1 },
  target: { ...typography.callout, color: colors.textSecondary, fontVariant: ["tabular-nums"] },
  separator: { height: StyleSheet.hairlineWidth, backgroundColor: colors.border, marginLeft: 72 },
});
