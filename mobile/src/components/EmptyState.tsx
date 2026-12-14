// What a screen shows when there is nothing to list yet or loading failed:
// an icon, a title, a message and an optional button like "Try Again".
import { type SFSymbol, SymbolView } from "expo-symbols";
import { StyleSheet, Text, View } from "react-native";

import { AppButton } from "@/components/AppButton";
import { colors, radius, spacing, typography } from "@/theme";

type EmptyStateProps = {
  icon: SFSymbol;
  title: string;
  message: string;
  actionTitle?: string;
  onAction?: () => void;
};

export function EmptyState({ icon, title, message, actionTitle, onAction }: EmptyStateProps) {
  return (
    <View style={styles.container}>
      <View style={styles.iconCircle}>
        <SymbolView name={icon} size={24} tintColor={colors.accent} />
      </View>
      <Text style={styles.title}>{title}</Text>
      <Text style={styles.message}>{message}</Text>
      {actionTitle && onAction ? (
        <View style={styles.action}>
          <AppButton title={actionTitle} kind="secondary" onPress={onAction} />
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { alignItems: "center", gap: spacing.sm, paddingVertical: spacing.xl, paddingHorizontal: spacing.lg },
  iconCircle: {
    width: 52,
    height: 52,
    borderRadius: radius.pill,
    backgroundColor: colors.accentDim,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: spacing.xs,
  },
  title: { ...typography.headline, color: colors.textPrimary, textAlign: "center" },
  message: { ...typography.callout, color: colors.textSecondary, textAlign: "center" },
  action: { alignSelf: "stretch", marginTop: spacing.sm },
});
