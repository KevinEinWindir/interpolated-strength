// Sign in screen: app name, email and password, and a link to create an account.
import { Link } from "expo-router";
import { useState } from "react";
import { StyleSheet, Text, View } from "react-native";

import { errorMessage } from "@/api";
import { useAuth } from "@/auth";
import { APP_NAME } from "@/config";
import { AppTitle } from "@/components/AppTitle";
import { Screen } from "@/components/Screen";
import { AppButton } from "@/components/AppButton";
import { TextField } from "@/components/TextField";
import { colors, radius, spacing, typography } from "@/theme";

export default function SignInScreen() {
  const { signIn, startupError, retryStartup } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const canSubmit = email.trim() !== "" && password !== "";

  async function handleSignIn() {
    setIsSubmitting(true);
    setError(null);
    try {
      // On success the root layout swaps this screen for the tabs.
      await signIn(email, password);
    } catch (caught) {
      setError(errorMessage(caught));
      setIsSubmitting(false);
    }
  }

  return (
    <Screen centered>
      <View style={styles.header}>
        <AppTitle />
        <Text style={styles.tagline}>Log your workouts. Estimate your strength.</Text>
      </View>

      {/* Shows when a saved login couldn't be checked because the backend was down */}
      {startupError ? (
        <View style={styles.banner}>
          <Text style={styles.bannerText}>{startupError}</Text>
          <AppButton title="Retry" kind="ghost" onPress={retryStartup} />
        </View>
      ) : null}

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
        label="Password"
        icon="lock"
        value={password}
        onChangeText={setPassword}
        secure
        autoCapitalize="none"
        autoComplete="current-password"
        textContentType="password"
      />

      {error ? <Text style={styles.error}>{error}</Text> : null}

      <AppButton
        title="Sign in"
        onPress={handleSignIn}
        loading={isSubmitting}
        disabled={!canSubmit}
      />

      <View style={styles.footer}>
        <Text style={styles.footerText}>New to {APP_NAME}?</Text>
        <Link href="/sign-up" replace style={styles.link}>
          Create account
        </Link>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { alignItems: "center", gap: spacing.md, marginBottom: spacing.xl },
  tagline: { ...typography.callout, color: colors.textSecondary, textAlign: "center" },
  banner: {
    gap: spacing.md,
    padding: spacing.lg,
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
  },
  bannerText: { ...typography.callout, color: colors.textSecondary },
  error: { ...typography.footnote, color: colors.danger },
  footer: { flexDirection: "row", justifyContent: "center", gap: spacing.xs },
  footerText: { ...typography.subheadline, color: colors.textSecondary },
  link: { ...typography.subheadline, color: colors.accent, fontWeight: "600" },
});
