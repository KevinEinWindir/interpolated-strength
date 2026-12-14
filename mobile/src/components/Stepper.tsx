// A number with − and + buttons, like:  Sets  (−) 3 (+)
// The buttons stop at min and max, so the value is always valid.
import { SymbolView } from "expo-symbols";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { colors, spacing, typography } from "@/theme";

type StepperProps = {
  label: string;
  value: number;
  min: number;
  max: number;
  onChange: (value: number) => void;
};

export function Stepper({ label, value, min, max, onChange }: StepperProps) {
  return (
    <View style={styles.row}>
      <Text style={styles.label}>{label}</Text>
      <Pressable
        onPress={() => onChange(value - 1)}
        disabled={value <= min}
        hitSlop={8}
        accessibilityLabel={`Fewer ${label.toLowerCase()}`}
      >
        <SymbolView
          name="minus.circle"
          size={26}
          tintColor={value <= min ? colors.textTertiary : colors.accent}
        />
      </Pressable>
      <Text style={styles.value}>{value}</Text>
      <Pressable
        onPress={() => onChange(value + 1)}
        disabled={value >= max}
        hitSlop={8}
        accessibilityLabel={`More ${label.toLowerCase()}`}
      >
        <SymbolView
          name="plus.circle"
          size={26}
          tintColor={value >= max ? colors.textTertiary : colors.accent}
        />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  label: { ...typography.subheadline, color: colors.textSecondary },
  // A fixed width keeps the + button from moving when the number gains a digit.
  value: {
    ...typography.headline,
    color: colors.textPrimary,
    width: 30,
    textAlign: "center",
    fontVariant: ["tabular-nums"],
  },
});
