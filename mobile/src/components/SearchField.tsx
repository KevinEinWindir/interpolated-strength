// A search box: magnifying glass, text, and an x button to clear it.
import { SymbolView } from "expo-symbols";
import { Pressable, StyleSheet, TextInput, View } from "react-native";

import { colors, radius, spacing, typography } from "@/theme";

type SearchFieldProps = {
  value: string;
  onChangeText: (text: string) => void;
  placeholder: string;
};

export function SearchField({ value, onChangeText, placeholder }: SearchFieldProps) {
  return (
    <View style={styles.field}>
      <SymbolView name="magnifyingglass" size={16} tintColor={colors.textTertiary} />
      <TextInput
        style={styles.input}
        value={value}
        onChangeText={onChangeText}
        placeholder={placeholder}
        placeholderTextColor={colors.textTertiary}
        selectionColor={colors.accent}
        autoCorrect={false}
        autoCapitalize="none"
        returnKeyType="search"
        clearButtonMode="never"
      />
      {value !== "" ? (
        <Pressable onPress={() => onChangeText("")} accessibilityLabel="Clear search" hitSlop={10}>
          <SymbolView name="xmark.circle.fill" size={16} tintColor={colors.textTertiary} />
        </Pressable>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  field: {
    height: 44,
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.sm,
    paddingHorizontal: spacing.md,
    backgroundColor: colors.surface,
    borderRadius: radius.md,
  },
  input: { flex: 1, height: "100%", ...typography.body, color: colors.textPrimary },
});
