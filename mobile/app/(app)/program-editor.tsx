// Create or edit a program (a sheet). /program-editor starts a new one and
// /program-editor?id=7 edits program 7. Everything stays on this screen until
// Save, which sends the whole program to the backend in one request.
import { router, useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { ActivityIndicator, Alert, StyleSheet, Text } from "react-native";

import { errorMessage, fetchProgram, type ProgramDay, type ProgramInput, saveProgram } from "@/api";
import { useAuth } from "@/auth";
import { AppButton } from "@/components/AppButton";
import { DayEditor } from "@/components/DayEditor";
import { ExercisePicker } from "@/components/ExercisePicker";
import { Screen } from "@/components/Screen";
import { TextField } from "@/components/TextField";
import { colors, typography } from "@/theme";

// The backend's limit on days in one program.
const MAX_DAYS = 14;

const emptyDay: ProgramDay = { name: "", exercises: [] };

// What still has to be filled in before saving, or null if nothing.
function whatIsMissing(name: string, days: ProgramDay[]): string | null {
  if (name.trim() === "") return "Give the program a name.";
  for (const [index, day] of days.entries()) {
    if (day.name.trim() === "") return `Give Day ${index + 1} a name.`;
    if (day.exercises.length === 0) return `Add at least one exercise to Day ${index + 1}.`;
  }
  return null;
}

export default function ProgramEditorScreen() {
  const { id } = useLocalSearchParams<{ id?: string }>();
  const { token } = useAuth();
  const [name, setName] = useState("");
  const [days, setDays] = useState<ProgramDay[]>([emptyDay]); // days[0] is Day 1
  // Which day an exercise is being picked for. null = picker closed.
  const [pickingFor, setPickingFor] = useState<number | null>(null);
  const [isLoading, setIsLoading] = useState(id !== undefined); // editing: load first
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // When editing, fill the form with the saved program.
  useEffect(() => {
    if (id === undefined || token === null) return;
    fetchProgram(token, Number(id))
      .then((program) => {
        setName(program.name);
        setDays(program.days);
      })
      .catch((caught) => setError(errorMessage(caught)))
      .finally(() => setIsLoading(false));
  }, [id, token]);

  // Replaces one day with a new copy (React state is never edited in place).
  function changeDay(index: number, changed: ProgramDay) {
    setDays(days.map((day, i) => (i === index ? changed : day)));
  }

  function removeDay(index: number) {
    const remove = () => setDays(days.filter((_, i) => i !== index));
    // An empty day is removed right away. A day with exercises asks first.
    if (days[index].exercises.length === 0) {
      remove();
      return;
    }
    Alert.alert(`Remove Day ${index + 1}?`, "Its exercises are removed from the program.", [
      { text: "Cancel", style: "cancel" },
      { text: "Remove Day", style: "destructive", onPress: remove },
    ]);
  }

  async function save() {
    if (token === null) return;
    setIsSaving(true);
    setError(null);
    try {
      const body: ProgramInput = {
        name: name.trim(),
        days: days.map((day) => ({
          name: day.name.trim(),
          // Send only what the backend stores (not the exercise names).
          exercises: day.exercises.map(({ exercise_id, target_sets, target_reps }) => ({
            exercise_id,
            target_sets,
            target_reps,
          })),
        })),
      };
      if (id === undefined) {
        // New program: open it in place of this sheet, where it can be set as active.
        const created = await saveProgram(token, body);
        router.replace(`/program/${created.id}`);
      } else {
        await saveProgram(token, body, Number(id));
        router.back();
      }
    } catch (caught) {
      setError(errorMessage(caught));
      setIsSaving(false);
    }
  }

  if (isLoading) {
    return (
      <Screen hasHeader>
        <ActivityIndicator color={colors.accent} />
      </Screen>
    );
  }

  const missing = whatIsMissing(name, days);

  return (
    <Screen hasHeader>
      <TextField
        label="Program name"
        icon="pencil"
        value={name}
        onChangeText={setName}
        placeholder="e.g. Upper/Lower"
        autoCapitalize="words"
        maxLength={60} // the backend's limit
      />

      {days.map((day, index) => (
        // Days have no id, so the key is the position.
        <DayEditor
          key={index}
          number={index + 1}
          day={day}
          onChange={(changed) => changeDay(index, changed)}
          onAddExercise={() => setPickingFor(index)}
          // No remove button when there is only one day, since a program needs at least one.
          onRemove={days.length > 1 ? () => removeDay(index) : undefined}
        />
      ))}

      {days.length < MAX_DAYS ? (
        <AppButton title="Add Day" kind="ghost" onPress={() => setDays([...days, emptyDay])} />
      ) : null}

      {error !== null ? <Text style={styles.error}>{error}</Text> : null}
      {missing !== null ? <Text style={styles.missing}>{missing}</Text> : null}

      <AppButton
        title={id === undefined ? "Create Program" : "Save Program"}
        onPress={save}
        loading={isSaving}
        disabled={missing !== null}
      />

      <ExercisePicker
        visible={pickingFor !== null}
        onClose={() => setPickingFor(null)}
        onSelect={(exercise) => {
          if (pickingFor === null) return;
          const day = days[pickingFor];
          // A new exercise starts at 3 sets of 8. The steppers change it.
          const added = {
            exercise_id: exercise.id,
            exercise_name: exercise.name,
            target_sets: 3,
            target_reps: 8,
          };
          changeDay(pickingFor, { ...day, exercises: [...day.exercises, added] });
          setPickingFor(null);
        }}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  missing: { ...typography.footnote, color: colors.textSecondary, textAlign: "center" },
  error: { ...typography.footnote, color: colors.danger, textAlign: "center" },
});
