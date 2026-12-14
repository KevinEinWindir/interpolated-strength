// History screen: every saved workout, newest first, grouped by month.
import { router, useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";

import { errorMessage, fetchWorkouts, type WorkoutSummary } from "@/api";
import { useAuth } from "@/auth";
import { Card } from "@/components/Card";
import { EmptyState } from "@/components/EmptyState";
import { Screen } from "@/components/Screen";
import { WorkoutRow } from "@/components/WorkoutRow";
import { formatMonthYear } from "@/format";
import { colors, spacing, typography } from "@/theme";

// How many workouts to load (the most the backend sends in one page).
const PAGE_SIZE = 100;

export default function HistoryScreen() {
  const { token, user } = useAuth();
  const [workouts, setWorkouts] = useState<WorkoutSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    if (token === null) return;
    setError(null);
    try {
      setWorkouts(await fetchWorkouts(token, PAGE_SIZE));
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  // Reload when the screen comes back into view, like after deleting a workout.
  useFocusEffect(
    useCallback(() => {
      load();
    }, [token]),
  );

  if (user === null) return null;
  if (error !== null) {
    return (
      <Screen hasHeader>
        <EmptyState
          icon="exclamationmark.triangle"
          title="Couldn't load your history"
          message={error}
          actionTitle="Try Again"
          onAction={load}
        />
      </Screen>
    );
  }
  if (workouts === null) {
    return (
      <Screen hasHeader>
        <ActivityIndicator color={colors.accent} />
      </Screen>
    );
  }
  if (workouts.length === 0) {
    return (
      <Screen hasHeader>
        <EmptyState
          icon="clock"
          title="No workouts yet"
          message="Your completed workouts will appear here with every set you logged."
        />
      </Screen>
    );
  }

  // Group the workouts by month: [["October 2026", [...]], ...].
  const months: [string, WorkoutSummary[]][] = [];
  for (const workout of workouts) {
    const month = formatMonthYear(workout.started_at);
    const last = months[months.length - 1];
    if (last && last[0] === month) last[1].push(workout);
    else months.push([month, [workout]]);
  }

  return (
    <Screen hasHeader>
      {months.map(([month, items]) => (
        <View key={month} style={styles.section}>
          <Text style={styles.month}>{month}</Text>
          <Card>
            {items.map((item, index) => (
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
        </View>
      ))}
    </Screen>
  );
}

const styles = StyleSheet.create({
  section: { gap: spacing.sm },
  month: { ...typography.headline, color: colors.textSecondary },
  separator: { height: StyleSheet.hairlineWidth, backgroundColor: colors.border, marginLeft: 72 },
});
