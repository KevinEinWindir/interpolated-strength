// One past workout in a list: calendar badge, name and day, then volume and duration.
import { SymbolView } from "expo-symbols";
import { Pressable, StyleSheet, Text, View } from "react-native";

import type { WorkoutSummary } from "@/api";
import { formatDuration, formatRelativeDay } from "@/format";
import { colors, radius, spacing, typography } from "@/theme";
import { formatVolume, type UnitSystem } from "@/units";

type WorkoutRowProps = {
  workout: WorkoutSummary;
  unit: UnitSystem;
  onPress: () => void;
};

export function WorkoutRow({ workout, unit, onPress }: WorkoutRowProps) {
  const date = new Date(workout.started_at);
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      style={({ pressed }) => [styles.row, pressed && styles.pressed]}
    >
      {/* Month above day, like OCT / 15. */}
      <View style={styles.badge}>
        <Text style={styles.badgeMonth}>
          {date.toLocaleDateString(undefined, { month: "short" }).toUpperCase()}
        </Text>
        <Text style={styles.badgeDay}>{date.getDate()}</Text>
      </View>
      <View style={styles.text}>
        <Text style={styles.name}>{workout.name}</Text>
        <Text style={styles.subtitle}>
          {formatRelativeDay(workout.started_at)} · {workout.set_count} sets
        </Text>
      </View>
      <View style={styles.stats}>
        <Text style={styles.stat}>{formatVolume(workout.total_volume_kg, unit)}</Text>
        <Text style={styles.statSecondary}>
          {formatDuration(workout.started_at, workout.finished_at)}
        </Text>
      </View>
      <SymbolView name="chevron.right" size={13} tintColor={colors.textTertiary} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.md,
    paddingVertical: spacing.md,
    paddingHorizontal: spacing.lg,
  },
  pressed: { backgroundColor: colors.surfacePressed },
  badge: {
    width: 44,
    height: 44,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceElevated,
    alignItems: "center",
    justifyContent: "center",
  },
  badgeMonth: { ...typography.caption, fontSize: 10, color: colors.accent },
  badgeDay: { ...typography.headline, color: colors.textPrimary },
  text: { flex: 1, gap: 2 },
  name: { ...typography.body, color: colors.textPrimary },
  subtitle: { ...typography.footnote, color: colors.textSecondary },
  stats: { alignItems: "flex-end", gap: 2 },
  stat: { ...typography.subheadline, color: colors.textPrimary },
  statSecondary: { ...typography.footnote, color: colors.textSecondary },
});
