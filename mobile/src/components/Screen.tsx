// The frame every screen sits in: background color, safe-area padding (notch and
// home indicator), scrolling, and moving content up when the keyboard opens.
import type { ReactNode } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, Text } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { colors, layout, spacing, typography } from "@/theme";

type ScreenProps = {
  title?: string; // large title at the top
  centered?: boolean; // centers the content vertically (sign-in screen)
  // True on screens with a navigation bar. The bar already clears the notch, so no top padding.
  hasHeader?: boolean;
  children: ReactNode;
};

export function Screen({ title, centered = false, hasHeader = false, children }: ScreenProps) {
  return (
    <SafeAreaView
      style={styles.safeArea}
      edges={hasHeader ? ["left", "right"] : ["top", "left", "right"]}
    >
      <KeyboardAvoidingView
        style={styles.fill}
        // iOS needs padding added under the content when the keyboard opens.
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        <ScrollView
          contentContainerStyle={[styles.content, centered && styles.centered]}
          // Let taps on buttons work while the keyboard is open.
          keyboardShouldPersistTaps="handled"
        >
          {title ? <Text style={styles.title}>{title}</Text> : null}
          {children}
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: { flex: 1, backgroundColor: colors.background },
  fill: { flex: 1 },
  content: {
    flexGrow: 1,
    paddingHorizontal: layout.screenPadding,
    paddingVertical: spacing.lg,
    gap: spacing.lg,
  },
  centered: { justifyContent: "center" },
  title: { ...typography.largeTitle, color: colors.textPrimary, marginBottom: spacing.sm },
});
