// One saved workout with every set. Opened from a list it shows Delete Workout.
// Opened with ?completed=1 (right after Finish) it shows "Workout Complete" and Done.
import { router, useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { ActivityIndicator, Alert, StyleSheet, Text, View } from "react-native";

import { errorMessage, deleteWorkout, fetchWorkout, type WorkoutDetail } from "@/api";
import { useAuth } from "@/auth";
import { AppButton } from "@/components/AppButton";
import { Card } from "@/components/Card";
import { EmptyState } from "@/components/EmptyState";
import { Screen } from "@/components/Screen";
import { SetLine } from "@/components/SetLine";
import { StatTile } from "@/components/StatTile";
import { formatDuration, formatFullDate } from "@/format";
import { colors, spacing, typography } from "@/theme";
import { formatVolume } from "@/units";

export default function WorkoutDetailScreen() {
  const { id, completed } = useLocalSearchParams<{ id: string; completed?: string }>();
  const { token, user } = useAuth();
  const [workout, setWorkout] = useState<WorkoutDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    if (token === null) return;
    setError(null);
    try {
      setWorkout(await fetchWorkout(token, Number(id)));
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  useEffect(() => {
    load();
  }, [id, token]);

  function confirmDelete() {
    Alert.alert("Delete this workout?", "Its sets will be removed from your history.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Delete Workout",
        style: "destructive",
        onPress: async () => {
          if (token === null) return;
          try {
            await deleteWorkout(token, Number(id));
            router.back();
          } catch (caught) {
            setError(errorMessage(caught));
          }
        },
      },
    ]);
  }

  if (user === null) return null;
  if (error !== null) {
    return (
      <Screen hasHeader>
        <EmptyState
          icon="exclamationmark.triangle"
          title="Couldn't load this workout"
          message={error}
          actionTitle="Try Again"
          onAction={load}
        />
      </Screen>
    );
  }
  if (workout === null) {
    return (
      <Screen hasHeader>
        <ActivityIndicator color={colors.accent} />
      </Screen>
    );
  }

  // Totals come from the sets. Warm-ups don't count toward volume.
  const sets = workout.exercises.flatMap((exercise) => exercise.sets);
  const volumeKg = sets
    .filter((set) => !set.is_warmup)
    .reduce((total, set) => total + set.weight_kg * set.reps, 0);

  return (
    <Screen hasHeader>
      {completed ? (
        <View style={styles.banner}>
          <Text style={styles.bannerTitle}>Workout Complete</Text>
          <Text style={styles.bannerText}>Logged and in the books.</Text>
        </View>
      ) : null}

      <View>
        <Text style={styles.name}>{workout.name}</Text>
        <Text style={styles.date}>{formatFullDate(workout.started_at)}</Text>
      </View>

      <View style={styles.tiles}>
        <StatTile label="Duration" value={formatDuration(workout.started_at, workout.finished_at)} />
        <StatTile label="Sets" value={String(sets.length)} />
        <StatTile label="Exercises" value={String(workout.exercises.length)} />
        <StatTile label="Volume" value={formatVolume(volumeKg, user.unit_system)} />
      </View>

      {workout.exercises.map((exercise) => (
        <Card key={exercise.position} style={styles.exerciseCard}>
          <View style={styles.exerciseHeader}>
            <Text style={styles.exerciseName}>{exercise.exercise_name}</Text>
            <Text style={styles.setCount}>{exercise.sets.length} sets</Text>
          </View>
          {exercise.sets.map((set, index) => (
            <SetLine key={index} number={index + 1} set={set} unit={user.unit_system} />
          ))}
        </Card>
      ))}

      {completed ? (
        // "/" is the Train tab. dismissTo closes every screen opened on top of it.
        <AppButton title="Done" onPress={() => router.dismissTo("/")} />
      ) : (
        <AppButton title="Delete Workout" kind="ghost" onPress={confirmDelete} />
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  banner: { alignItems: "center", gap: spacing.xs, paddingVertical: spacing.md },
  bannerTitle: { ...typography.title, color: colors.success },
  bannerText: { ...typography.callout, color: colors.textSecondary },
  name: { ...typography.title2, color: colors.textPrimary },
  date: { ...typography.subheadline, color: colors.textSecondary, marginTop: spacing.xs },
  tiles: { flexDirection: "row", flexWrap: "wrap", gap: spacing.md },
  exerciseCard: { padding: spacing.lg, gap: spacing.sm },
  exerciseHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "baseline" },
  exerciseName: { ...typography.headline, color: colors.textPrimary, flex: 1 },
  setCount: { ...typography.footnote, color: colors.textSecondary },
});
