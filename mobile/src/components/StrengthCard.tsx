// The Strength card on an exercise's screen: estimated one-rep max (1RM) and a recommended weight.
// The backend calculates every number. This card only converts to lb/kg and rounds.
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";

import type { StrengthEstimate } from "@/api";
import { Card } from "@/components/Card";
import { EmptyState } from "@/components/EmptyState";
import { Stepper } from "@/components/Stepper";
import { formatRelativeDay } from "@/format";
import { colors, spacing, typography } from "@/theme";
import { formatToStep, formatWeight, plateStep, type UnitSystem } from "@/units";

type StrengthCardProps = {
  // undefined while loading, null if it could not be loaded
  strength: StrengthEstimate | null | undefined;
  unit: UnitSystem;
  targetReps: number;
  onChangeReps: (reps: number) => void;
};

export function StrengthCard({ strength, unit, targetReps, onChangeReps }: StrengthCardProps) {
  if (strength === undefined) return <ActivityIndicator color={colors.accent} />;
  if (strength === null) {
    return <Text style={styles.note}>Couldn't load the strength estimate.</Text>;
  }

  const { estimated_1rm_kg, recommended_weight_kg, latest_set, epley_1rm_kg, brzycki_1rm_kg } =
    strength;
  // These are all null together, when no usable set has been logged yet.
  if (
    estimated_1rm_kg === null ||
    recommended_weight_kg === null ||
    latest_set === null ||
    epley_1rm_kg === null ||
    brzycki_1rm_kg === null
  ) {
    return (
      <Card>
        <EmptyState
          icon="chart.line.uptrend.xyaxis"
          title="No estimate yet"
          message="Log a set of 12 reps or fewer with weight on the bar, and your estimated one-rep max shows up here."
        />
      </Card>
    );
  }

  return (
    <Card style={styles.card}>
      <Text style={styles.label}>ESTIMATED ONE-REP MAX</Text>
      <Text style={styles.estimate}>{formatToStep(estimated_1rm_kg, unit, 1)}</Text>
      <Text style={styles.note}>
        {strength.method === "personalized"
          ? `Personalized: your best lifts over ${strength.session_count} workouts, with older ones counting for less.`
          : "From your last workout, using Epley's formula. After a few more workouts with this exercise, the estimate will use your history."}
      </Text>

      <View style={styles.separator} />
      <Row label="Epley formula, last workout" value={formatToStep(epley_1rm_kg, unit, 1)} />
      <Row label="Brzycki formula, last workout" value={formatToStep(brzycki_1rm_kg, unit, 1)} />
      <Text style={styles.note}>
        Both from {formatWeight(latest_set.weight_kg, unit)} × {latest_set.reps} (
        {formatRelativeDay(latest_set.performed_at)}).
      </Text>

      <View style={styles.separator} />
      <Stepper label="Target reps" value={targetReps} min={1} max={12} onChange={onChangeReps} />
      {/* I show the reps from the backend's answer, so the label always matches the weight. */}
      <Row
        label={`Recommended for ${strength.target_reps} ${strength.target_reps === 1 ? "rep" : "reps"}`}
        value={formatToStep(recommended_weight_kg, unit, plateStep(unit))}
        isHighlighted
      />
      <Text style={styles.note}>An estimate from your logged sets, not a guarantee.</Text>
    </Card>
  );
}

// One "label ... value" line of the card.
function Row({ label, value, isHighlighted = false }: { label: string; value: string; isHighlighted?: boolean }) {
  return (
    <View style={styles.row}>
      <Text style={styles.rowLabel}>{label}</Text>
      <Text style={[styles.rowValue, isHighlighted && styles.highlighted]}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: { padding: spacing.lg, gap: spacing.sm },
  label: { ...typography.caption, color: colors.textSecondary },
  estimate: { ...typography.largeTitle, color: colors.textPrimary, fontVariant: ["tabular-nums"] },
  note: { ...typography.footnote, color: colors.textSecondary },
  separator: {
    height: StyleSheet.hairlineWidth,
    backgroundColor: colors.border,
    marginVertical: spacing.xs,
  },
  row: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  rowLabel: { ...typography.callout, color: colors.textPrimary },
  rowValue: { ...typography.callout, color: colors.textSecondary, fontVariant: ["tabular-nums"] },
  highlighted: { ...typography.headline, color: colors.accent },
});
