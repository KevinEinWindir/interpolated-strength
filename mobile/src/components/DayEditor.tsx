// One day in the program editor: its name, its exercises with sets and reps, and Add Exercise.
// It keeps no state. The editor screen owns the program and gets each change through onChange.
import { SymbolView } from "expo-symbols";
import { Pressable, StyleSheet, Text, View } from "react-native";

import type { ProgramDay, TemplateExercise } from "@/api";
import { AppButton } from "@/components/AppButton";
import { Card } from "@/components/Card";
import { SectionHeader } from "@/components/SectionHeader";
import { Stepper } from "@/components/Stepper";
import { TextField } from "@/components/TextField";
import { colors, spacing, typography } from "@/theme";

type DayEditorProps = {
  number: number; // 1 for Day 1
  day: ProgramDay;
  onChange: (day: ProgramDay) => void;
  onAddExercise: () => void; // opens the exercise picker for this day
  onRemove?: () => void; // left out when it is the program's only day
};

export function DayEditor({ number, day, onChange, onAddExercise, onRemove }: DayEditorProps) {
  function updateExercise(index: number, changes: Partial<TemplateExercise>) {
    const exercises = day.exercises.map((exercise, i) =>
      i === index ? { ...exercise, ...changes } : exercise,
    );
    onChange({ ...day, exercises });
  }

  function removeExercise(index: number) {
    onChange({ ...day, exercises: day.exercises.filter((_, i) => i !== index) });
  }

  return (
    <View style={styles.day}>
      <SectionHeader
        title={`Day ${number}`}
        actionTitle={onRemove ? "Remove Day" : undefined}
        onAction={onRemove}
      />
      <TextField
        label="Day name"
        icon="pencil"
        value={day.name}
        onChangeText={(name) => onChange({ ...day, name })}
        placeholder="e.g. Upper A"
        autoCapitalize="words"
        maxLength={60} // the backend's limit
      />

      {day.exercises.map((exercise, index) => (
        // The same exercise may be planned twice, so the key is its position.
        <Card key={index} style={styles.exerciseCard}>
          <View style={styles.exerciseHeader}>
            <Text style={styles.exerciseName}>{exercise.exercise_name}</Text>
            <Pressable
              onPress={() => removeExercise(index)}
              hitSlop={10}
              accessibilityLabel={`Remove ${exercise.exercise_name}`}
            >
              <SymbolView name="xmark" size={14} tintColor={colors.textTertiary} />
            </Pressable>
          </View>
          {/* Same limits as the backend (1 to 10 sets, 1 to 100 reps). */}
          <View style={styles.steppers}>
            <Stepper
              label="Sets"
              value={exercise.target_sets}
              min={1}
              max={10}
              onChange={(value) => updateExercise(index, { target_sets: value })}
            />
            <Stepper
              label="Reps"
              value={exercise.target_reps}
              min={1}
              max={100}
              onChange={(value) => updateExercise(index, { target_reps: value })}
            />
          </View>
        </Card>
      ))}

      <AppButton title="Add Exercise" kind="secondary" onPress={onAddExercise} />
    </View>
  );
}

const styles = StyleSheet.create({
  day: { gap: spacing.md },
  exerciseCard: { padding: spacing.lg, gap: spacing.md },
  exerciseHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  exerciseName: { ...typography.headline, color: colors.textPrimary, flex: 1 },
  steppers: { flexDirection: "row", justifyContent: "space-between" },
});
