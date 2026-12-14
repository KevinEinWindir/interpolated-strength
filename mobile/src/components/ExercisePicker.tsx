// The exercise browser as a sheet that slides up, to pick one exercise.
// I used a Modal and not a separate screen so the screen underneath stays exactly as it was.
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import type { ExerciseSummary } from "@/api";
import { ExerciseBrowser } from "@/components/ExerciseBrowser";
import { colors, layout, spacing, typography } from "@/theme";

type ExercisePickerProps = {
  visible: boolean;
  onSelect: (exercise: ExerciseSummary) => void; // the parent hides the sheet after this
  onClose: () => void; // Cancel, or swiping the sheet down
};

export function ExercisePicker({ visible, onSelect, onClose }: ExercisePickerProps) {
  return (
    <Modal
      visible={visible}
      animationType="slide"
      presentationStyle="pageSheet"
      onRequestClose={onClose}
    >
      <View style={styles.sheet}>
        <View style={styles.header}>
          <Pressable onPress={onClose} hitSlop={10} style={styles.side} accessibilityRole="button">
            <Text style={styles.cancel}>Cancel</Text>
          </Pressable>
          <Text style={styles.title}>Add Exercise</Text>
          {/* Empty box as wide as Cancel, so the title stays centered. */}
          <View style={styles.side} />
        </View>
        <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
          <ExerciseBrowser onSelect={onSelect} />
        </ScrollView>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  sheet: { flex: 1, backgroundColor: colors.background },
  header: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: layout.screenPadding,
    paddingVertical: spacing.lg,
  },
  side: { width: 70 },
  cancel: { ...typography.body, color: colors.accent },
  title: { ...typography.headline, color: colors.textPrimary, flex: 1, textAlign: "center" },
  content: { paddingHorizontal: layout.screenPadding, paddingBottom: spacing.xxl },
});
