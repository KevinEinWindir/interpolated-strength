// Search and browse the exercises. Used by the Exercises tab and the exercise picker.
// All 161 exercises load once and get filtered on the phone, so results update while typing.
import { useEffect, useState } from "react";
import { ActivityIndicator, ScrollView, StyleSheet, View } from "react-native";

import { errorMessage, type ExerciseSummary, fetchExercises, MUSCLE_GROUPS, type MuscleGroup } from "@/api";
import { useAuth } from "@/auth";
import { Card } from "@/components/Card";
import { Chip } from "@/components/Chip";
import { EmptyState } from "@/components/EmptyState";
import { ExerciseRow } from "@/components/ExerciseRow";
import { RowSeparator } from "@/components/ListRow";
import { SearchField } from "@/components/SearchField";
import { formatLabel } from "@/format";
import { colors, spacing } from "@/theme";

export function ExerciseBrowser({ onSelect }: { onSelect: (exercise: ExerciseSummary) => void }) {
  const { token } = useAuth();
  const [exercises, setExercises] = useState<ExerciseSummary[] | null>(null); // null = loading
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [group, setGroup] = useState<MuscleGroup | null>(null); // null = "All"

  async function load() {
    if (token === null) return;
    setError(null);
    try {
      setExercises(await fetchExercises(token));
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  useEffect(() => {
    load();
  }, [token]);

  // Match on the name, muscle group or equipment, ignoring upper/lower case.
  const query = search.trim().toLowerCase();
  const visible = (exercises ?? []).filter(
    (exercise) =>
      (group === null || exercise.muscle_group === group) &&
      (query === "" ||
        [exercise.name, exercise.muscle_group, formatLabel(exercise.equipment)].some((text) =>
          text.toLowerCase().includes(query),
        )),
  );

  function clearFilters() {
    setSearch("");
    setGroup(null);
  }

  return (
    <View style={styles.container}>
      <SearchField value={search} onChangeText={setSearch} placeholder="Search exercises" />

      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chips}>
        <Chip label="All" selected={group === null} onPress={() => setGroup(null)} />
        {MUSCLE_GROUPS.map((name) => (
          <Chip
            key={name}
            label={name}
            selected={group === name}
            // Tapping the selected chip again goes back to "All".
            onPress={() => setGroup(group === name ? null : name)}
          />
        ))}
      </ScrollView>

      {error !== null ? (
        <Card>
          <EmptyState
            icon="exclamationmark.triangle"
            title="Couldn't load exercises"
            message={error}
            actionTitle="Try Again"
            onAction={load}
          />
        </Card>
      ) : exercises === null ? (
        <ActivityIndicator color={colors.accent} style={styles.loading} />
      ) : visible.length === 0 ? (
        <Card>
          <EmptyState
            icon="magnifyingglass"
            title="No matches"
            message="Nothing matches that search. Try another name or clear the filters."
            actionTitle="Clear Filters"
            onAction={clearFilters}
          />
        </Card>
      ) : (
        <Card>
          {visible.map((exercise, index) => (
            <View key={exercise.id}>
              {index > 0 ? <RowSeparator /> : null}
              <ExerciseRow exercise={exercise} onPress={() => onSelect(exercise)} />
            </View>
          ))}
        </Card>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { gap: spacing.md },
  chips: { gap: spacing.sm },
  loading: { marginTop: spacing.xl },
});
