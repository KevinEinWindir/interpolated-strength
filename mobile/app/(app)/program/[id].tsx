// Program screen: its days and exercises, with buttons to set it active, edit,
// share or delete it. Only one program is active at a time.
import { router, useFocusEffect, useLocalSearchParams } from "expo-router";
import { useCallback, useState } from "react";
import { ActivityIndicator, Alert, StyleSheet, Text, View } from "react-native";

import { errorMessage, deleteProgram, fetchProgram, type ProgramDetail, setProgramActive } from "@/api";
import { useAuth } from "@/auth";
import { AppButton } from "@/components/AppButton";
import { Card } from "@/components/Card";
import { EmptyState } from "@/components/EmptyState";
import { Screen } from "@/components/Screen";
import { plural } from "@/format";
import { colors, spacing, typography } from "@/theme";

export default function ProgramDetailScreen() {
  // id comes from the route /program/<id>.
  const { id } = useLocalSearchParams<{ id: string }>();
  const { token } = useAuth();
  const [program, setProgram] = useState<ProgramDetail | null>(null);
  const [isChangingActive, setIsChangingActive] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    if (token === null) return;
    setError(null);
    try {
      setProgram(await fetchProgram(token, Number(id)));
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  // Reload when the screen comes back into view (after editing the program).
  useFocusEffect(
    useCallback(() => {
      load();
    }, [id, token]),
  );

  async function changeActive(isActive: boolean) {
    if (token === null) return;
    setIsChangingActive(true);
    try {
      await setProgramActive(token, Number(id), isActive);
      await load(); // show what the backend now says
    } catch (caught) {
      setError(errorMessage(caught));
    }
    setIsChangingActive(false);
  }

  function confirmDelete() {
    Alert.alert(
      "Delete this program?",
      "Its days are deleted with it. Workouts you already logged are kept.",
      [
        { text: "Cancel", style: "cancel" },
        {
          text: "Delete Program",
          style: "destructive",
          onPress: async () => {
            if (token === null) return;
            try {
              await deleteProgram(token, Number(id));
              router.back();
            } catch (caught) {
              setError(errorMessage(caught));
            }
          },
        },
      ],
    );
  }

  if (error !== null) {
    return (
      <Screen hasHeader>
        <EmptyState
          icon="exclamationmark.triangle"
          title="Couldn't load this program"
          message={error}
          actionTitle="Try Again"
          onAction={load}
        />
      </Screen>
    );
  }
  if (program === null) {
    return (
      <Screen hasHeader>
        <ActivityIndicator color={colors.accent} />
      </Screen>
    );
  }

  return (
    <Screen hasHeader>
      <View>
        <Text style={styles.name}>{program.name}</Text>
        <Text style={styles.subtitle}>
          {plural(program.days.length, "day")}
          {program.is_active ? " · Active program" : ""}
        </Text>
      </View>

      {program.is_active ? (
        <>
          <Text style={styles.note}>
            This is your active program. Day {program.next_day + 1} is next: start it from the
            Train tab.
          </Text>
          <AppButton
            title="Stop Using This Program"
            kind="secondary"
            onPress={() => changeActive(false)}
            loading={isChangingActive}
          />
        </>
      ) : (
        <AppButton
          title="Set as Active Program"
          onPress={() => changeActive(true)}
          loading={isChangingActive}
        />
      )}

      {program.days.map((day, dayIndex) => (
        // Days have no id, so the key is the position.
        <Card key={dayIndex} style={styles.day}>
          <Text style={styles.dayNumber}>
            Day {dayIndex + 1}
            {program.is_active && dayIndex === program.next_day ? " · Next" : ""}
          </Text>
          <Text style={styles.dayName}>{day.name}</Text>
          {day.exercises.map((exercise, index) => (
            <View key={index} style={styles.row}>
              <Text style={styles.exerciseName}>{exercise.exercise_name}</Text>
              <Text style={styles.target}>
                {exercise.target_sets} × {exercise.target_reps}
              </Text>
            </View>
          ))}
        </Card>
      ))}

      <AppButton
        title="Edit Program"
        kind="secondary"
        onPress={() => router.push(`/program-editor?id=${program.id}`)}
      />
      <AppButton
        title="Share Program"
        kind="secondary"
        // The name goes in the route (encoded, since it can have "/" or spaces)
        // so the sheet can show it without loading the program again.
        onPress={() =>
          router.push(`/share-program?id=${program.id}&name=${encodeURIComponent(program.name)}`)
        }
      />
      <AppButton title="Delete Program" kind="ghost" onPress={confirmDelete} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  name: { ...typography.title2, color: colors.textPrimary },
  subtitle: { ...typography.subheadline, color: colors.textSecondary, marginTop: spacing.xs },
  note: { ...typography.callout, color: colors.textSecondary },
  day: { padding: spacing.lg, gap: spacing.sm },
  dayNumber: { ...typography.footnote, color: colors.textTertiary },
  dayName: { ...typography.headline, color: colors.textPrimary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  exerciseName: { ...typography.callout, color: colors.textSecondary, flex: 1 },
  target: { ...typography.callout, color: colors.textSecondary, fontVariant: ["tabular-nums"] },
});
