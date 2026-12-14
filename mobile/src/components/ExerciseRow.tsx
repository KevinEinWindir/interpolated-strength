// One exercise in a list: icon, name, and "Chest · Barbell" under it.
import type { ExerciseSummary } from "@/api";
import { ListRow } from "@/components/ListRow";
import { formatLabel } from "@/format";

type ExerciseRowProps = {
  exercise: ExerciseSummary;
  onPress: () => void;
};

export function ExerciseRow({ exercise, onPress }: ExerciseRowProps) {
  return (
    <ListRow
      icon="dumbbell.fill"
      title={exercise.name}
      subtitle={`${exercise.muscle_group} · ${formatLabel(exercise.equipment)}`}
      onPress={onPress}
    />
  );
}
