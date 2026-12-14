// A labeled text field with an icon. The border turns blue while typing, and
// password fields get an eye button to show or hide the text.
import { type SFSymbol, SymbolView } from "expo-symbols";
import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, type TextInputProps, View } from "react-native";

import { colors, layout, radius, spacing, typography } from "@/theme";

type TextFieldProps = {
  label: string;
  icon: SFSymbol; // shown inside the field, like "envelope"
  value: string;
  onChangeText: (text: string) => void;
  secure?: boolean; // hides the text (passwords)
} & Pick<
  TextInputProps,
  "keyboardType" | "autoComplete" | "textContentType" | "autoCapitalize" | "placeholder" | "maxLength"
>;

export function TextField({
  label,
  icon,
  value,
  onChangeText,
  secure = false,
  ...inputOptions
}: TextFieldProps) {
  const [isFocused, setIsFocused] = useState(false);
  const [isRevealed, setIsRevealed] = useState(false);

  return (
    <View style={styles.container}>
      <Text style={styles.label}>{label}</Text>
      <View style={[styles.field, isFocused && styles.fieldFocused]}>
        <SymbolView
          name={icon}
          size={18}
          tintColor={isFocused ? colors.accent : colors.textTertiary}
        />
        <TextInput
          style={styles.input}
          value={value}
          onChangeText={onChangeText}
          onFocus={() => setIsFocused(true)}
          onBlur={() => setIsFocused(false)}
          secureTextEntry={secure && !isRevealed}
          autoCorrect={false}
          placeholderTextColor={colors.textTertiary}
          selectionColor={colors.accent}
          {...inputOptions}
        />
        {secure ? (
          <Pressable
            onPress={() => setIsRevealed(!isRevealed)}
            accessibilityLabel={isRevealed ? "Hide password" : "Show password"}
            hitSlop={12}
          >
            <SymbolView name={isRevealed ? "eye.slash" : "eye"} size={18} tintColor={colors.textTertiary} />
          </Pressable>
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { gap: spacing.sm },
  label: { ...typography.caption, color: colors.textSecondary },
  field: {
    height: layout.controlHeight,
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.md,
    paddingHorizontal: spacing.lg,
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
  },
  fieldFocused: { borderColor: colors.accent },
  input: { flex: 1, height: "100%", ...typography.body, color: colors.textPrimary },
});
