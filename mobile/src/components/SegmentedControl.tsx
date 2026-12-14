// A choice between a few options side by side, like the iOS segmented control: [ lb | kg ]
import { Pressable, StyleSheet, Text, View } from "react-native";

import { colors, radius, spacing, typography } from "@/theme";

// T is the type of the option values, so onSelect gives back one of them and not just any text.
type SegmentedControlProps<T extends string> = {
  // label is what is shown ("lb"), spoken is what VoiceOver reads ("Pounds").
  options: { value: T; label: string; spoken: string }[];
  selected: T;
  onSelect: (value: T) => void;
  disabled?: boolean; // grayed out and ignores taps
};

export function SegmentedControl<T extends string>({
  options,
  selected,
  onSelect,
  disabled = false,
}: SegmentedControlProps<T>) {
  return (
    <View style={[styles.track, disabled && styles.disabled]}>
      {options.map((option) => {
        const isSelected = option.value === selected;
        return (
          <Pressable
            key={option.value}
            onPress={() => onSelect(option.value)}
            // Tapping the option that is already selected does nothing.
            disabled={disabled || isSelected}
            accessibilityRole="button"
            accessibilityLabel={option.spoken}
            accessibilityState={{ selected: isSelected, disabled }}
            style={[styles.segment, isSelected && styles.selected]}
          >
            <Text style={[styles.label, isSelected && styles.selectedLabel]}>{option.label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  track: {
    flexDirection: "row",
    backgroundColor: colors.surfaceElevated,
    borderRadius: radius.sm,
    padding: 2,
  },
  segment: {
    minWidth: 56,
    paddingVertical: spacing.xs + 2,
    paddingHorizontal: spacing.md,
    // A little smaller than the track's radius, so the corners stay parallel.
    borderRadius: radius.sm - 2,
    alignItems: "center",
  },
  selected: { backgroundColor: colors.accent },
  label: { ...typography.subheadline, color: colors.textSecondary },
  selectedLabel: { color: colors.onAccent },
  disabled: { opacity: 0.4 },
});
