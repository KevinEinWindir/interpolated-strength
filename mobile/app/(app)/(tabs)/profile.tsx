// Profile tab: who is logged in, the lb/kg switch, a link to Connections, and Sign Out.
import { router } from "expo-router";
import { useState } from "react";
import { Alert, StyleSheet, Text, View } from "react-native";

import { errorMessage } from "@/api";
import { useActiveWorkout } from "@/activeWorkout";
import { useAuth } from "@/auth";
import { AppButton } from "@/components/AppButton";
import { Card } from "@/components/Card";
import { ListRow } from "@/components/ListRow";
import { Screen } from "@/components/Screen";
import { SegmentedControl } from "@/components/SegmentedControl";
import { APP_NAME } from "@/config";
import { colors, layout, radius, spacing, typography } from "@/theme";
import type { UnitSystem } from "@/units";

const UNIT_OPTIONS: { value: UnitSystem; label: string; spoken: string }[] = [
  { value: "imperial", label: "lb", spoken: "Pounds" },
  { value: "metric", label: "kg", spoken: "Kilograms" },
];

export default function ProfileScreen() {
  const { user, signOut, setUnitSystem } = useAuth();
  const { workout } = useActiveWorkout();
  const [isSavingUnits, setIsSavingUnits] = useState(false);
  const [unitsError, setUnitsError] = useState<string | null>(null);

  // The tabs only show when someone is logged in, but TypeScript can't know that.
  if (user === null) return null;

  const memberSince = new Date(user.created_at).toLocaleDateString(undefined, {
    month: "long",
    year: "numeric",
  });

  // Weights typed into a running workout are text in the current unit ("135"
  // means 135 lb). Switching now would make Finish read them as kg, so I lock
  // the lb/kg switch while a workout is running.
  const hasWorkoutInProgress = workout !== null;

  // Saves the unit to the account. Every screen then shows weights in it.
  async function handleChangeUnits(unitSystem: UnitSystem) {
    setUnitsError(null);
    setIsSavingUnits(true);
    try {
      await setUnitSystem(unitSystem);
    } catch (caught) {
      // Not saved (like when the backend is down), so the switch stays where it was.
      setUnitsError(errorMessage(caught));
    }
    setIsSavingUnits(false);
  }

  function confirmSignOut() {
    Alert.alert(`Sign out of ${APP_NAME}?`, undefined, [
      { text: "Cancel", style: "cancel" },
      { text: "Sign Out", style: "destructive", onPress: () => signOut() },
    ]);
  }

  return (
    <Screen title="Profile">
      <View style={styles.identity}>
        {/* First letter of the username in a circle */}
        <View style={styles.avatar}>
          <Text style={styles.avatarLetter}>{user.username[0].toUpperCase()}</Text>
        </View>
        <Text style={styles.username}>@{user.username}</Text>
        <Text style={styles.email}>{user.email}</Text>
      </View>

      <View style={styles.settings}>
        <View style={styles.card}>
          <View style={styles.row}>
            <Text style={styles.rowLabel}>Units</Text>
            <SegmentedControl
              options={UNIT_OPTIONS}
              selected={user.unit_system}
              onSelect={handleChangeUnits}
              disabled={isSavingUnits || hasWorkoutInProgress}
            />
          </View>
          <View style={styles.separator} />
          <InfoRow label="Member since" value={memberSince} />
        </View>
        {unitsError ? (
          <Text style={[styles.note, styles.error]}>{unitsError}</Text>
        ) : (
          <Text style={styles.note}>
            {hasWorkoutInProgress
              ? "Finish or discard your workout to change units."
              : "Weights are shown and entered in this unit."}
          </Text>
        )}
      </View>

      <Card>
        <ListRow
          icon="person.2"
          title="Connections"
          subtitle="Follow people and share programs"
          onPress={() => router.push("/connections")}
        />
      </Card>

      <AppButton title="Sign Out" kind="destructive" onPress={confirmSignOut} />
    </Screen>
  );
}

// One "label ... value" line in the settings card.
function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.row}>
      <Text style={styles.rowLabel}>{label}</Text>
      <Text style={styles.rowValue}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  identity: { alignItems: "center", gap: spacing.xs, marginBottom: spacing.sm },
  avatar: {
    width: 88,
    height: 88,
    borderRadius: radius.pill,
    backgroundColor: colors.accent,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: spacing.sm,
  },
  avatarLetter: { ...typography.largeTitle, color: colors.onAccent },
  username: { ...typography.title3, color: colors.textPrimary },
  email: { ...typography.subheadline, color: colors.textSecondary },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: spacing.lg,
  },
  settings: { gap: spacing.sm },
  // Min height keeps the row with the switch as tall as the text row.
  row: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    minHeight: layout.controlHeight,
  },
  note: { ...typography.footnote, color: colors.textSecondary, paddingHorizontal: spacing.lg },
  error: { color: colors.danger },
  rowLabel: { ...typography.body, color: colors.textPrimary },
  rowValue: { ...typography.body, color: colors.textSecondary },
  separator: { height: StyleSheet.hairlineWidth, backgroundColor: colors.separator },
});
