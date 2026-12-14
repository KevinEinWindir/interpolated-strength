// One user in a list: first letter in a circle, "@username", and a small
// button on the right (Follow, Following, Send, ...).
import { Pressable, StyleSheet, Text, View } from "react-native";

import { colors, radius, spacing, typography } from "@/theme";

type UserRowProps = {
  username: string;
  buttonTitle: string;
  buttonFilled: boolean; // blue when there is something to do, gray outline when it is done
  onPress?: () => void; // leave out to show the button without making it tappable
};

export function UserRow({ username, buttonTitle, buttonFilled, onPress }: UserRowProps) {
  return (
    <View style={styles.row}>
      <View style={styles.avatar}>
        <Text style={styles.avatarLetter}>{username[0].toUpperCase()}</Text>
      </View>
      <Text style={styles.username} numberOfLines={1}>
        @{username}
      </Text>
      <Pressable
        onPress={onPress}
        disabled={onPress === undefined}
        accessibilityRole="button"
        hitSlop={8}
        style={({ pressed }) => [
          styles.button,
          buttonFilled && styles.buttonFilled,
          pressed && styles.pressed,
        ]}
      >
        <Text style={[styles.buttonTitle, buttonFilled && styles.buttonTitleFilled]}>
          {buttonTitle}
        </Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  // Same padding and circle size as ListRow, so the two kinds of row line up.
  row: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.md,
    paddingVertical: spacing.md,
    paddingHorizontal: spacing.lg,
  },
  avatar: {
    width: 36,
    height: 36,
    borderRadius: radius.pill,
    backgroundColor: colors.accentDim,
    alignItems: "center",
    justifyContent: "center",
  },
  avatarLetter: { ...typography.headline, color: colors.accent },
  username: { ...typography.body, color: colors.textPrimary, flex: 1 },
  button: {
    minWidth: 92,
    height: 32,
    paddingHorizontal: spacing.md,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: "center",
    justifyContent: "center",
  },
  buttonFilled: { backgroundColor: colors.accent, borderColor: colors.accent },
  pressed: { opacity: 0.7 },
  buttonTitle: { ...typography.subheadline, color: colors.textSecondary },
  buttonTitleFilled: { color: colors.onAccent },
});
