// The app's name as a heading with a chart icon above it.
import { SymbolView } from "expo-symbols";
import { StyleSheet, Text, View } from "react-native";

import { APP_NAME } from "@/config";
import { colors, spacing, typography } from "@/theme";

export function AppTitle() {
  return (
    <View style={styles.container} accessibilityRole="header">
      <SymbolView name="chart.line.uptrend.xyaxis" size={40} tintColor={colors.accent} />
      <Text style={styles.name}>{APP_NAME}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { alignItems: "center", gap: spacing.md },
  name: { ...typography.title, color: colors.textPrimary, textAlign: "center" },
});
