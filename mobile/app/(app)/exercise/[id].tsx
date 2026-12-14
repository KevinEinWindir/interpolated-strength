// Exercise screen: estimated strength with a recommended weight, past sets, and how to do it.
import { useLocalSearchParams } from "expo-router";
import { SymbolView } from "expo-symbols";
import { useEffect, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";

import {
  type ExerciseDetail,
  type ExerciseHistoryEntry,
  fetchExercise,
  fetchExerciseHistory,
  fetchStrength,
  type StrengthEstimate,
  errorMessage,
} from "@/api";
import { useAuth } from "@/auth";
import { Card } from "@/components/Card";
import { EmptyState } from "@/components/EmptyState";
import { Screen } from "@/components/Screen";
import { SectionHeader } from "@/components/SectionHeader";
import { SetLine } from "@/components/SetLine";
import { StrengthCard } from "@/components/StrengthCard";
import { formatLabel, formatRelativeDay } from "@/format";
import { colors, radius, spacing, typography } from "@/theme";

export default function ExerciseDetailScreen() {
  // id comes from the route /exercise/<id>.
  const { id } = useLocalSearchParams<{ id: string }>();
  const { token, user } = useAuth();
  const [exercise, setExercise] = useState<ExerciseDetail | null>(null);
  const [history, setHistory] = useState<ExerciseHistoryEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Strength card: the reps to recommend a weight for, and the backend's answer
  // (undefined = loading, null = could not load).
  const [targetReps, setTargetReps] = useState(8);
  const [strength, setStrength] = useState<StrengthEstimate | null | undefined>(undefined);

  async function load() {
    if (token === null) return;
    setError(null);
    try {
      // Send both requests at the same time.
      const [detail, past] = await Promise.all([
        fetchExercise(token, Number(id)),
        fetchExerciseHistory(token, Number(id)),
      ]);
      setExercise(detail);
      setHistory(past);
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  useEffect(() => {
    load();
  }, [id, token]);

  // Ask for the strength estimate again whenever the target reps change.
  useEffect(() => {
    if (token === null) return;
    // Tapping + twice sends two requests and the answers can come back in either
    // order. The cleanup at the bottom makes the older answer get ignored.
    let isCurrent = true;
    fetchStrength(token, Number(id), targetReps)
      .then((result) => {
        if (isCurrent) setStrength(result);
      })
      .catch(() => {
        if (isCurrent) setStrength(null);
      });
    return () => {
      isCurrent = false;
    };
  }, [id, token, targetReps]);

  if (user === null) return null;

  if (error !== null) {
    return (
      <Screen hasHeader>
        <EmptyState
          icon="exclamationmark.triangle"
          title="Couldn't load this exercise"
          message={error}
          actionTitle="Try Again"
          onAction={load}
        />
      </Screen>
    );
  }
  if (exercise === null || history === null) {
    return (
      <Screen hasHeader>
        <ActivityIndicator color={colors.accent} />
      </Screen>
    );
  }

  return (
    <Screen hasHeader>
      <View style={styles.header}>
        <View style={styles.icon}>
          <SymbolView name="dumbbell.fill" size={22} tintColor={colors.accent} />
        </View>
        <Text style={styles.name}>{exercise.name}</Text>
        <Text style={styles.subtitle}>
          {exercise.muscle_group} · {formatLabel(exercise.equipment)} ·{" "}
          {formatLabel(exercise.mechanics)}
        </Text>
      </View>

      <SectionHeader title="Strength" />
      <StrengthCard
        strength={strength}
        unit={user.unit_system}
        targetReps={targetReps}
        onChangeReps={setTargetReps}
      />

      <SectionHeader title="Your history" />
      {history.length === 0 ? (
        <Card>
          <EmptyState
            icon="clock"
            title="No sets logged yet"
            message="Log this exercise in a workout and every set will show up here."
          />
        </Card>
      ) : (
        history.map((entry) => (
          <Card key={entry.workout_id} style={styles.card}>
            <Text style={styles.historyDate}>
              {formatRelativeDay(entry.started_at)} · {entry.workout_name}
            </Text>
            {entry.sets.map((set, index) => (
              <SetLine key={index} number={index + 1} set={set} unit={user.unit_system} />
            ))}
          </Card>
        ))
      )}

      <SectionHeader title="How to do it" />
      <Card style={styles.card}>
        <Text style={styles.body}>{exercise.setup}</Text>
        {exercise.cues.map((cue) => (
          <Text key={cue} style={styles.cue}>
            • {cue}
          </Text>
        ))}
      </Card>

      <SectionHeader title="Muscles" />
      <Card style={styles.card}>
        <Text style={styles.label}>Primary</Text>
        <Text style={styles.body}>{exercise.primary_muscles.map(formatLabel).join(", ")}</Text>
        {exercise.secondary_muscles.length > 0 ? (
          <>
            <Text style={[styles.label, styles.spaced]}>Secondary</Text>
            <Text style={styles.body}>
              {exercise.secondary_muscles.map(formatLabel).join(", ")}
            </Text>
          </>
        ) : null}
      </Card>
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { alignItems: "center", gap: spacing.sm, marginBottom: spacing.sm },
  icon: {
    width: 56,
    height: 56,
    borderRadius: radius.pill,
    backgroundColor: colors.accentDim,
    alignItems: "center",
    justifyContent: "center",
  },
  name: { ...typography.title2, color: colors.textPrimary, textAlign: "center" },
  subtitle: { ...typography.subheadline, color: colors.textSecondary },
  card: { padding: spacing.lg, gap: spacing.sm },
  historyDate: { ...typography.headline, color: colors.textPrimary },
  body: { ...typography.callout, color: colors.textPrimary },
  cue: { ...typography.callout, color: colors.textSecondary },
  label: { ...typography.caption, color: colors.textSecondary },
  spaced: { marginTop: spacing.sm },
});
