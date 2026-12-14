// A program someone shared with the user. Import Program saves the user's own
// copy and leaves the sender's alone. Dismiss removes it from the list.
import { router, useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { ActivityIndicator, Alert, StyleSheet, Text, View } from "react-native";

import { errorMessage, dismissShare, fetchShare, importShare, type ShareDetail } from "@/api";
import { useAuth } from "@/auth";
import { AppButton } from "@/components/AppButton";
import { Card } from "@/components/Card";
import { EmptyState } from "@/components/EmptyState";
import { Screen } from "@/components/Screen";
import { plural } from "@/format";
import { colors, spacing, typography } from "@/theme";

export default function SharedProgramScreen() {
  // id comes from the route /shared/<id>.
  const { id } = useLocalSearchParams<{ id: string }>();
  const { token } = useAuth();
  const [share, setShare] = useState<ShareDetail | null>(null); // null = loading
  const [isImporting, setIsImporting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (token === null) return;
    fetchShare(token, Number(id))
      .then(setShare)
      .catch((caught) => setError(errorMessage(caught)));
  }, [id, token]);

  async function importProgram() {
    if (token === null) return;
    setIsImporting(true);
    setError(null);
    try {
      const copy = await importShare(token, Number(id));
      // replace and not push: the share is gone after importing, so Back from
      // the new program should go to the Programs tab, not here.
      router.replace(`/program/${copy.id}`);
    } catch (caught) {
      setError(errorMessage(caught));
      setIsImporting(false);
    }
  }

  function confirmDismiss() {
    Alert.alert("Dismiss this program?", "It is removed from your list without being saved.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Dismiss",
        style: "destructive",
        onPress: async () => {
          if (token === null) return;
          try {
            await dismissShare(token, Number(id));
            router.back();
          } catch (caught) {
            setError(errorMessage(caught));
          }
        },
      },
    ]);
  }

  if (share === null) {
    return (
      <Screen hasHeader>
        {error !== null ? (
          <EmptyState
            icon="exclamationmark.triangle"
            title="Couldn't load this program"
            message={error}
          />
        ) : (
          <ActivityIndicator color={colors.accent} />
        )}
      </Screen>
    );
  }

  return (
    <Screen hasHeader>
      <View>
        <Text style={styles.name}>{share.program_name}</Text>
        <Text style={styles.subtitle}>
          Shared by @{share.sender_username} · {plural(share.days.length, "day")}
        </Text>
      </View>

      {share.days.map((day, dayIndex) => (
        <Card key={dayIndex} style={styles.day}>
          <Text style={styles.dayNumber}>Day {dayIndex + 1}</Text>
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

      <Text style={styles.note}>
        Importing saves your own copy of this program and its days. Changing your copy does not
        change @{share.sender_username}'s.
      </Text>
      {error !== null ? <Text style={styles.error}>{error}</Text> : null}

      <AppButton title="Import Program" onPress={importProgram} loading={isImporting} />
      <AppButton title="Dismiss" kind="ghost" onPress={confirmDismiss} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  name: { ...typography.title2, color: colors.textPrimary },
  subtitle: { ...typography.subheadline, color: colors.textSecondary, marginTop: spacing.xs },
  day: { padding: spacing.lg, gap: spacing.sm },
  dayNumber: { ...typography.footnote, color: colors.textTertiary },
  dayName: { ...typography.headline, color: colors.textPrimary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  exerciseName: { ...typography.callout, color: colors.textSecondary, flex: 1 },
  target: { ...typography.callout, color: colors.textSecondary, fontVariant: ["tabular-nums"] },
  note: { ...typography.footnote, color: colors.textSecondary },
  error: { ...typography.footnote, color: colors.danger, textAlign: "center" },
});
