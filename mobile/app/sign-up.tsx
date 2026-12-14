// Create account screen: email, username, password, and a live checklist of the
// password rules. The username is how other users find you to share programs.
import { Link } from "expo-router";
import { SymbolView } from "expo-symbols";
import { useState } from "react";
import { StyleSheet, Text, View } from "react-native";

import { errorMessage } from "@/api";
import { useAuth } from "@/auth";
import { Screen } from "@/components/Screen";
import { AppButton } from "@/components/AppButton";
import { TextField } from "@/components/TextField";
import { colors, spacing, typography } from "@/theme";

// One line of the checklist under the password fields.
type Rule = { label: string; isMet: boolean };

export default function SignUpScreen() {
  const { signUp } = useAuth();
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // The password rules (the backend checks the same four).
  const passwordRules: Rule[] = [
    { label: "At least 8 characters", isMet: password.length >= 8 },
    { label: "One uppercase letter", isMet: /[A-Z]/.test(password) },
    { label: "One lowercase letter", isMet: /[a-z]/.test(password) },
    { label: "One number", isMet: /[0-9]/.test(password) },
  ];
  const passwordsMatch = confirm !== "" && password === confirm;
  // A quick email check: contains "@" and ".".
  const emailLooksValid = email.trim().includes("@") && email.trim().includes(".");
  // Same rule as the backend: 3 to 20 letters, numbers or underscores.
  const usernameIsValid = /^[A-Za-z0-9_]{3,20}$/.test(username.trim());

  const canSubmit =
    emailLooksValid &&
    usernameIsValid &&
    passwordRules.every((rule) => rule.isMet) &&
    passwordsMatch;

  async function handleCreateAccount() {
    setIsSubmitting(true);
    setError(null);
    try {
      // On success the root layout swaps this screen for the tabs.
      await signUp(email, username, password);
    } catch (caught) {
      setError(errorMessage(caught));
      setIsSubmitting(false);
    }
  }

  return (
    <Screen>
      <View style={styles.header}>
        <Text style={styles.title}>Create account</Text>
        <Text style={styles.subtitle}>Start tracking every rep that matters.</Text>
      </View>

      <TextField
        label="Email"
        icon="envelope"
        value={email}
        onChangeText={setEmail}
        keyboardType="email-address"
        autoCapitalize="none"
        autoComplete="email"
        textContentType="emailAddress"
      />
      <TextField
        label="Username"
        icon="at"
        value={username}
        onChangeText={setUsername}
        autoCapitalize="none"
        autoComplete="username-new"
        textContentType="username"
      />
      <TextField
        label="Password"
        icon="lock"
        value={password}
        onChangeText={setPassword}
        secure
        autoCapitalize="none"
        autoComplete="new-password"
        textContentType="newPassword"
      />
      <TextField
        label="Confirm password"
        icon="lock.rotation"
        value={confirm}
        onChangeText={setConfirm}
        secure
        autoCapitalize="none"
        textContentType="newPassword"
      />

      <View style={styles.rules}>
        {passwordRules.map((rule) => (
          <RuleRow key={rule.label} rule={rule} />
        ))}
        <RuleRow rule={{ label: "Passwords match", isMet: passwordsMatch }} />
        <RuleRow rule={{ label: "Username: 3–20 letters, numbers or _", isMet: usernameIsValid }} />
      </View>

      {error ? <Text style={styles.error}>{error}</Text> : null}

      <AppButton
        title="Create account"
        onPress={handleCreateAccount}
        loading={isSubmitting}
        disabled={!canSubmit}
      />

      <View style={styles.footer}>
        <Text style={styles.footerText}>Already have an account?</Text>
        <Link href="/sign-in" replace style={styles.link}>
          Sign in
        </Link>
      </View>
    </Screen>
  );
}

// One checklist line: green check when met, gray circle when not.
function RuleRow({ rule }: { rule: Rule }) {
  return (
    <View style={styles.ruleRow}>
      <SymbolView
        name={rule.isMet ? "checkmark.circle.fill" : "circle"}
        size={16}
        tintColor={rule.isMet ? colors.success : colors.textTertiary}
      />
      <Text style={[styles.ruleText, rule.isMet && styles.ruleTextMet]}>{rule.label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  header: { gap: spacing.sm, marginTop: spacing.xl, marginBottom: spacing.sm },
  title: { ...typography.largeTitle, color: colors.textPrimary },
  subtitle: { ...typography.callout, color: colors.textSecondary },
  rules: { gap: spacing.sm },
  ruleRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  ruleText: { ...typography.footnote, color: colors.textTertiary },
  ruleTextMet: { color: colors.textSecondary },
  error: { ...typography.footnote, color: colors.danger },
  footer: { flexDirection: "row", justifyContent: "center", gap: spacing.xs },
  footerText: { ...typography.subheadline, color: colors.textSecondary },
  link: { ...typography.subheadline, color: colors.accent, fontWeight: "600" },
});
