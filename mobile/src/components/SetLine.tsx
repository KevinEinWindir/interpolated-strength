// One logged set as a line of text: "Set 1   225 lb × 8   WARM-UP".
import { StyleSheet, Text, View } from "react-native";

import type { LoggedSet } from "@/api";
import { colors, radius, spacing, typography } from "@/theme";
import { formatWeight, type UnitSystem } from "@/units";

type SetLineProps = {
  number: number;
  set: LoggedSet;
  unit: UnitSystem;
};

export function SetLine({ number, set, unit }: SetLineProps) {
  return (
    <View style={styles.row}>
      <Text style={styles.number}>Set {number}</Text>
      <Text style={styles.value}>
        {formatWeight(set.weight_kg, unit)} × {set.reps}
      </Text>
      {set.is_warmup ? <Text style={styles.tag}>WARM-UP</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  number: { ...typography.footnote, color: colors.textTertiary, width: 44 },
  value: { ...typography.callout, color: colors.textPrimary, fontVariant: ["tabular-nums"] },
  tag: {
    ...typography.caption,
    fontSize: 10,
    color: colors.textSecondary,
    backgroundColor: colors.surfaceElevated,
    paddingHorizontal: spacing.xs,
    borderRadius: radius.sm,
    overflow: "hidden",
  },
});
