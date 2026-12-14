// The app's standard button. Four kinds: primary (blue), secondary (gray),
// ghost (outlined, blue text) and destructive (red).
import { ActivityIndicator, Pressable, StyleSheet, Text } from "react-native";

import { colors, layout, radius, spacing, typography } from "@/theme";

type Kind = "primary" | "secondary" | "ghost" | "destructive";

type AppButtonProps = {
  title: string;
  onPress: () => void;
  kind?: Kind;
  loading?: boolean; // shows a spinner and ignores taps
  disabled?: boolean; // grayed out and ignores taps
};

export function AppButton({
  title,
  onPress,
  kind = "primary",
  loading = false,
  disabled = false,
}: AppButtonProps) {
  const inactive = disabled || loading;
  return (
    <Pressable
      onPress={onPress}
      disabled={inactive}
      accessibilityRole="button"
      accessibilityState={{ disabled: inactive, busy: loading }}
      // pressed is true while the button is held down.
      style={({ pressed }) => [
        styles.base,
        kindStyles[kind],
        pressed && styles.pressed,
        disabled && styles.disabled,
      ]}
    >
      {loading ? (
        <ActivityIndicator color={textColor[kind]} />
      ) : (
        <Text style={[styles.title, { color: textColor[kind] }]}>{title}</Text>
      )}
    </Pressable>
  );
}

const textColor: Record<Kind, string> = {
  primary: colors.onAccent,
  secondary: colors.textPrimary,
  ghost: colors.accent,
  destructive: colors.onAccent,
};

const kindStyles = StyleSheet.create({
  primary: { backgroundColor: colors.accent },
  secondary: { backgroundColor: colors.surfaceElevated, borderWidth: 1, borderColor: colors.border },
  ghost: { backgroundColor: "transparent", borderWidth: 1, borderColor: colors.border },
  destructive: { backgroundColor: colors.danger },
});

const styles = StyleSheet.create({
  base: {
    minHeight: layout.controlHeight,
    borderRadius: radius.lg,
    paddingHorizontal: spacing.lg,
    alignItems: "center",
    justifyContent: "center",
  },
  title: { ...typography.headline },
  pressed: { opacity: 0.8, transform: [{ scale: 0.98 }] },
  disabled: { opacity: 0.4 },
});
