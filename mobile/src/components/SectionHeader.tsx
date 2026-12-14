// A section title with an optional link on the right, like "See all".
import { Pressable, StyleSheet, Text, View } from "react-native";

import { colors, spacing, typography } from "@/theme";

type SectionHeaderProps = {
  title: string;
  actionTitle?: string;
  onAction?: () => void;
};

export function SectionHeader({ title, actionTitle, onAction }: SectionHeaderProps) {
  return (
    <View style={styles.row}>
      <Text style={styles.title}>{title}</Text>
      {actionTitle && onAction ? (
        <Pressable onPress={onAction} hitSlop={10} accessibilityRole="button">
          <Text style={styles.action}>{actionTitle}</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "baseline",
    marginTop: spacing.sm,
  },
  title: { ...typography.title3, color: colors.textPrimary },
  action: { ...typography.subheadline, color: colors.accent },
});
