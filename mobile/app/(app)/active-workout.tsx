// Logging a workout, full screen, one exercise at a time. Previous and Next move
// between exercises, and Next turns into Finish Workout on the last one.
import { router } from "expo-router";
import { SymbolView } from "expo-symbols";
import { useEffect, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  type AlertButton,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { errorMessage } from "@/api";
import { type DraftExercise, useActiveWorkout } from "@/activeWorkout";
import { useAuth } from "@/auth";
import { AppButton } from "@/components/AppButton";
import { EmptyState } from "@/components/EmptyState";
import { ExercisePicker } from "@/components/ExercisePicker";
import { SetRow } from "@/components/SetRow";
import { formatClock } from "@/format";
import { colors, layout, radius, spacing, typography } from "@/theme";
import { formatToStep, formatWeight, fromKg, plateStep, unitLabel, type UnitSystem } from "@/units";

// Open on the first exercise that still has a set to do, so a minimized workout
// picks up where it stopped. If every set is done, open on the last exercise.
function firstUnfinished(exercises: DraftExercise[]): number {
  const index = exercises.findIndex((exercise) => exercise.sets.some((set) => !set.isDone));
  return index === -1 ? Math.max(0, exercises.length - 1) : index;
}

export default function ActiveWorkoutScreen() {
  const { user } = useAuth();
  const { workout, addExercise, addSet, updateSet, removeExercise, finish, discard } =
    useActiveWorkout();
  const [now, setNow] = useState(Date.now());
  // Which exercise is on screen (0 = the first).
  const [index, setIndex] = useState(() => firstUnfinished(workout?.exercises ?? []));
  const [isPicking, setIsPicking] = useState(false);
  const [isFinishing, setIsFinishing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Padding for the notch and the home indicator. I use this hook because
  // inside a full-screen modal <SafeAreaView> measured itself while the screen
  // was still sliding in, which left the top bar under the status bar.
  const insets = useSafeAreaInsets();
  const safeArea = [styles.safeArea, { paddingTop: insets.top, paddingBottom: insets.bottom }];

  // Tick once a second so the clock updates.
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  if (isFinishing) {
    return (
      <View style={[safeArea, styles.centered]}>
        <ActivityIndicator color={colors.accent} />
      </View>
    );
  }

  if (workout === null || user === null) {
    return (
      <View style={safeArea}>
        <EmptyState
          icon="figure.strengthtraining.traditional"
          title="No workout in progress"
          message="Start one from the Train tab."
          actionTitle="Close"
          onAction={() => router.back()}
        />
      </View>
    );
  }

  const unit = user.unit_system;
  const count = workout.exercises.length;
  const allSets = workout.exercises.flatMap((exercise) => exercise.sets);
  const doneCount = allSets.filter((set) => set.isDone).length;
  // index can point past the end right after the last exercise is removed.
  const shown = Math.min(index, count - 1);
  const exercise: DraftExercise | undefined = workout.exercises[shown];
  const next: DraftExercise | undefined = workout.exercises[shown + 1];

  async function handleFinish() {
    setError(null);
    setIsFinishing(true);
    try {
      const saved = await finish();
      // Swap this screen for the saved workout, with the "Workout Complete" banner.
      router.replace(`/workout/${saved.id}?completed=1`);
    } catch (caught) {
      setError(errorMessage(caught));
      setIsFinishing(false);
    }
  }

  // End Workout: stop early and save what's checked off, or discard everything.
  function confirmEnd() {
    const buttons: AlertButton[] = [
      {
        text: "Discard Workout",
        style: "destructive",
        onPress: () => {
          router.back();
          discard();
        },
      },
      { text: "Keep Going", style: "cancel" },
    ];
    // Saving needs at least one checked set, same as the Finish Workout button.
    if (doneCount > 0) buttons.unshift({ text: "Finish and Save", onPress: handleFinish });
    Alert.alert(
      "End this workout?",
      doneCount > 0
        ? "Finish saves the sets you have checked off. Discard removes them for good."
        : "No set is checked off yet, so there is nothing to save.",
      buttons,
    );
  }

  function confirmRemove(removed: DraftExercise) {
    Alert.alert(`Remove ${removed.exercise.name}?`, "Its sets in this workout will be removed.", [
      { text: "Cancel", style: "cancel" },
      { text: "Remove", style: "destructive", onPress: () => removeExercise(removed.key) },
    ]);
  }

  return (
    <View style={safeArea}>
      <View style={styles.topBar}>
        <Pressable
          onPress={() => router.back()}
          hitSlop={12}
          style={styles.topBarSide}
          accessibilityLabel="Minimize workout"
        >
          <SymbolView name="chevron.down" size={20} tintColor={colors.textSecondary} />
        </Pressable>
        <View style={styles.titleBlock}>
          <Text style={styles.title} numberOfLines={1}>
            {workout.name}
          </Text>
          <Text style={styles.clock}>{formatClock((now - workout.startedAt.getTime()) / 1000)}</Text>
        </View>
        {/* Empty box as wide as the button so the title stays centered. I leave
            this corner free because Expo Go floats its tools button there. */}
        <View style={styles.topBarSide} />
      </View>

      {/* Progress bar: sets checked off out of all sets */}
      <View style={styles.progressTrack}>
        <View style={[styles.progressFill, { flex: doneCount }]} />
        <View style={{ flex: allSets.length - doneCount }} />
      </View>
      <Text style={styles.progress}>
        {doneCount} of {allSets.length} sets done
      </Text>

      <KeyboardAvoidingView
        style={styles.fill}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        {exercise === undefined ? (
          <View style={styles.content}>
            <EmptyState
              icon="dumbbell"
              title="Add your first exercise"
              message="Pick an exercise, then log each set's weight and reps."
              actionTitle="Add Exercise"
              onAction={() => setIsPicking(true)}
            />
            <AppButton title="End Workout" kind="ghost" onPress={confirmEnd} />
          </View>
        ) : (
          <>
            {/* The key makes React rebuild this part for each exercise, so the
                list starts at the top and the old keyboard closes. */}
            <ScrollView
              key={exercise.key}
              contentContainerStyle={styles.content}
              keyboardShouldPersistTaps="handled"
            >
              <View>
                <Text style={styles.step}>
                  EXERCISE {shown + 1} OF {count}
                </Text>
                <View style={styles.exerciseHeader}>
                  <Text style={styles.exerciseName}>{exercise.exercise.name}</Text>
                  <Pressable
                    onPress={() => confirmRemove(exercise)}
                    hitSlop={10}
                    accessibilityLabel={`Remove ${exercise.exercise.name}`}
                  >
                    <SymbolView name="xmark" size={16} tintColor={colors.textTertiary} />
                  </Pressable>
                </View>
                <Text style={styles.previous}>{previousText(exercise, unit)}</Text>
              </View>

              <View style={styles.sets}>
                <View style={styles.columnLabels}>
                  <Text style={[styles.columnLabel, styles.setColumn]}>SET</Text>
                  <Text style={[styles.columnLabel, styles.inputColumn]}>
                    {unitLabel(unit).toUpperCase()}
                  </Text>
                  <View style={styles.timesColumn} />
                  <Text style={[styles.columnLabel, styles.inputColumn]}>REPS</Text>
                  <View style={styles.checkColumn} />
                </View>

                {exercise.sets.map((set, setIndex) => {
                  const last = exercise.previous?.[setIndex];
                  return (
                    <SetRow
                      key={setIndex}
                      number={setIndex + 1}
                      set={set}
                      hintWeight={last ? String(fromKg(last.weight_kg, unit)) : ""}
                      // Reps hint: last time's reps, or the planned reps from the program day.
                      hintReps={String(last?.reps ?? exercise.target?.reps ?? "")}
                      onChange={(changes) => updateSet(exercise.key, setIndex, changes)}
                    />
                  );
                })}

                <Pressable onPress={() => addSet(exercise.key)} style={styles.addSet} hitSlop={6}>
                  <Text style={styles.addSetText}>+ Add set</Text>
                </Pressable>
              </View>

              {/* Spacer that pushes the two buttons to the bottom of a short page */}
              <View style={styles.fill} />
              <View style={styles.buttonRow}>
                <View style={styles.fill}>
                  <AppButton
                    title="Add Exercise"
                    kind="secondary"
                    onPress={() => setIsPicking(true)}
                  />
                </View>
                <View style={styles.fill}>
                  <AppButton title="End Workout" kind="ghost" onPress={confirmEnd} />
                </View>
              </View>
            </ScrollView>

            <View style={styles.bottomBar}>
              {error !== null ? <Text style={styles.error}>{error}</Text> : null}
              <Text style={styles.upNext} numberOfLines={1}>
                {next ? `Up next: ${next.exercise.name}` : "Last exercise"}
              </Text>
              <View style={styles.buttonRow}>
                <View style={styles.fill}>
                  <AppButton
                    title="Previous"
                    kind="secondary"
                    onPress={() => setIndex(shown - 1)}
                    disabled={shown === 0}
                  />
                </View>
                <View style={styles.nextButton}>
                  {next ? (
                    <AppButton title="Next Exercise" onPress={() => setIndex(shown + 1)} />
                  ) : (
                    <AppButton
                      title="Finish Workout"
                      onPress={handleFinish}
                      disabled={doneCount === 0}
                    />
                  )}
                </View>
              </View>
            </View>
          </>
        )}
      </KeyboardAvoidingView>

      <ExercisePicker
        visible={isPicking}
        onClose={() => setIsPicking(false)}
        onSelect={(picked) => {
          addExercise(picked);
          setIndex(count); // the new exercise goes last, so show it
          setIsPicking(false);
        }}
      />
    </View>
  );
}

// The gray text under the exercise name: the day's plan (with a suggested
// weight once there is enough history), then last time's sets.
function previousText(exercise: DraftExercise, unit: UnitSystem): string {
  const suggestion = exercise.suggestedKg
    ? ` · suggested ${formatToStep(exercise.suggestedKg, unit, plateStep(unit))}`
    : "";
  const plan = exercise.target
    ? `Plan: ${exercise.target.sets} × ${exercise.target.reps}${suggestion}\n`
    : "";
  if (exercise.previous === undefined) return `${plan}Loading last time…`;
  if (exercise.previous === null) return `${plan}First time logging this exercise`;
  // "\u00A0" is a space that can't wrap, so "175 lb × 8" stays on one line.
  const sets = exercise.previous.map((set) =>
    `${formatWeight(set.weight_kg, unit)} × ${set.reps}`.replace(/ /g, "\u00A0"),
  );
  return `${plan}Last time: ${sets.join(" · ")}`;
}

const styles = StyleSheet.create({
  safeArea: { flex: 1, backgroundColor: colors.background },
  centered: { justifyContent: "center", alignItems: "center" },
  fill: { flex: 1 },
  topBar: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: layout.screenPadding,
    paddingTop: spacing.sm,
  },
  // Both sides are the same width so the title between them stays centered.
  topBarSide: { width: 64 },
  titleBlock: { flex: 1, alignItems: "center" },
  title: { ...typography.headline, color: colors.textPrimary },
  clock: { ...typography.subheadline, color: colors.accent, fontVariant: ["tabular-nums"] },
  progressTrack: {
    flexDirection: "row",
    height: 4,
    borderRadius: radius.pill,
    backgroundColor: colors.surfaceElevated,
    overflow: "hidden",
    marginHorizontal: layout.screenPadding,
    marginTop: spacing.md,
  },
  progressFill: { backgroundColor: colors.accent },
  progress: {
    ...typography.footnote,
    color: colors.textSecondary,
    textAlign: "center",
    marginTop: spacing.xs,
  },
  // flexGrow lets a short page fill the screen so its last buttons sit at the bottom.
  content: {
    flexGrow: 1,
    paddingHorizontal: layout.screenPadding,
    paddingVertical: spacing.lg,
    gap: spacing.lg,
  },
  step: { ...typography.caption, color: colors.accent, letterSpacing: 1 },
  exerciseHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: spacing.md,
    marginTop: spacing.xs,
  },
  exerciseName: { ...typography.title, color: colors.textPrimary, flex: 1 },
  previous: { ...typography.subheadline, color: colors.textSecondary, marginTop: spacing.sm },
  sets: { gap: spacing.md },
  columnLabels: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  columnLabel: { ...typography.caption, color: colors.textTertiary, textAlign: "center" },
  // Same widths as in SetRow: the number badge, the "×" and the check button.
  setColumn: { width: 40 },
  inputColumn: { flex: 1 },
  timesColumn: { width: 12 },
  checkColumn: { width: 36 },
  addSet: { alignSelf: "flex-start", paddingVertical: spacing.sm },
  addSetText: { ...typography.headline, color: colors.accent },
  buttonRow: { flexDirection: "row", gap: spacing.md },
  bottomBar: {
    paddingHorizontal: layout.screenPadding,
    paddingTop: spacing.md,
    paddingBottom: spacing.sm,
    gap: spacing.sm,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.border,
  },
  upNext: { ...typography.footnote, color: colors.textSecondary, textAlign: "center" },
  // Twice as wide as Previous because it's the button used most.
  nextButton: { flex: 2 },
  error: { ...typography.footnote, color: colors.danger, textAlign: "center" },
});
