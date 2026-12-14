// Exercises tab: search and browse the exercises. Tapping one opens its screen.
import { router } from "expo-router";

import { ExerciseBrowser } from "@/components/ExerciseBrowser";
import { Screen } from "@/components/Screen";

export default function ExercisesScreen() {
  return (
    <Screen title="Exercises">
      <ExerciseBrowser onSelect={(exercise) => router.push(`/exercise/${exercise.id}`)} />
    </Screen>
  );
}
