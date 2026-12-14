// One set while logging a workout:  [ 1 ]  [ weight ]  ×  [ reps ]  ( ✓ )
// Tap the number to mark a warm-up (W). Warm-ups are saved but left out of volume and estimates.
import { SymbolView } from "expo-symbols";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";

import { type DraftSet, isSetComplete } from "@/activeWorkout";
import { colors, layout, radius, spacing, typography } from "@/theme";

type SetRowProps = {
  number: number;
  set: DraftSet;
  // Gray hints from last time, already in the user's unit. Empty if there are none.
  hintWeight: string;
  hintReps: string;
  onChange: (changes: Partial<DraftSet>) => void;
};

export function SetRow({ number, set, hintWeight, hintReps, onChange }: SetRowProps) {
  // The check only works once weight and reps are filled in. A checked set is locked.
  const canCheck = set.isDone || isSetComplete(set);
  return (
    <View style={[styles.row, set.isDone && styles.done]}>
      <Pressable
        onPress={() => onChange({ isWarmup: !set.isWarmup })}
        accessibilityLabel={set.isWarmup ? "Warm-up set; tap for a working set" : "Tap to mark as warm-up"}
        style={[styles.badge, set.isWarmup && styles.warmupBadge]}
      >
        <Text style={[styles.badgeText, set.isWarmup && styles.warmupText]}>
          {set.isWarmup ? "W" : number}
        </Text>
      </Pressable>

      <TextInput
        style={styles.input}
        value={set.weight}
        // Some keyboards type "," as the decimal point. Store it as ".".
        onChangeText={(text) => onChange({ weight: text.replace(",", ".") })}
        placeholder={hintWeight}
        placeholderTextColor={colors.textTertiary}
        keyboardType="decimal-pad"
        editable={!set.isDone}
        selectTextOnFocus
        accessibilityLabel={`Set ${number} weight`}
      />
      <Text style={styles.times}>×</Text>
      <TextInput
        style={styles.input}
        value={set.reps}
        onChangeText={(text) => onChange({ reps: text })}
        placeholder={hintReps}
        placeholderTextColor={colors.textTertiary}
        keyboardType="number-pad"
        editable={!set.isDone}
        selectTextOnFocus
        accessibilityLabel={`Set ${number} reps`}
      />

      <Pressable
        onPress={() => onChange({ isDone: !set.isDone })}
        disabled={!canCheck}
        hitSlop={8}
        accessibilityRole="checkbox"
        accessibilityState={{ checked: set.isDone, disabled: !canCheck }}
        accessibilityLabel={`Set ${number} done`}
      >
        <SymbolView
          name={set.isDone ? "checkmark.circle.fill" : "circle"}
          size={36}
          tintColor={set.isDone ? colors.success : canCheck ? colors.accent : colors.textTertiary}
        />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  // Big rows on purpose. During a workout one exercise has the whole screen.
  row: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  done: { opacity: 0.62 }, // a logged set is dimmed
  badge: {
    width: 40,
    height: 40,
    borderRadius: radius.pill,
    backgroundColor: colors.surfaceElevated,
    alignItems: "center",
    justifyContent: "center",
  },
  warmupBadge: { backgroundColor: colors.accentDim },
  badgeText: { ...typography.headline, color: colors.textPrimary },
  warmupText: { color: colors.accent },
  input: {
    flex: 1,
    height: layout.controlHeight,
    borderRadius: radius.md,
    backgroundColor: colors.surfaceElevated,
    color: colors.textPrimary,
    textAlign: "center",
    ...typography.title2,
    fontVariant: ["tabular-nums"],
  },
  // Fixed width, so the column labels in active-workout.tsx can line up with it.
  times: { ...typography.body, color: colors.textTertiary, width: 12, textAlign: "center" },
});
