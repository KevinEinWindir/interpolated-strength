// Root layout. It wraps every screen and decides which ones can show: the app
// when logged in, sign in and sign up when logged out.
import { DarkTheme, Stack, ThemeProvider } from "expo-router";
import * as SplashScreen from "expo-splash-screen";
import { StatusBar } from "expo-status-bar";

import { AuthProvider, useAuth } from "@/auth";
import { colors } from "@/theme";

// Keep the launch screen up until the saved login is checked, so the sign-in
// screen doesn't flash before the tabs show.
SplashScreen.preventAutoHideAsync();

// Colors the navigation library uses (backgrounds, tab bar, borders).
const navigationTheme = {
  ...DarkTheme,
  colors: {
    ...DarkTheme.colors,
    primary: colors.accent,
    background: colors.background,
    card: colors.backgroundElevated,
    text: colors.textPrimary,
    border: colors.separator,
  },
};

export default function RootLayout() {
  return (
    <AuthProvider>
      <ThemeProvider value={navigationTheme}>
        <StatusBar style="light" />
        <HideSplashWhenReady />
        <RootNavigator />
      </ThemeProvider>
    </AuthProvider>
  );
}

// Hides the launch screen once the saved login has been checked.
function HideSplashWhenReady() {
  const { isStarting } = useAuth();
  if (!isStarting) SplashScreen.hideAsync();
  return null;
}

// Stack.Protected picks the screens. When the user signs in or out, Expo
// Router moves to an allowed screen by itself.
function RootNavigator() {
  const { user } = useAuth();
  return (
    <Stack screenOptions={{ headerShown: false }}>
      <Stack.Protected guard={user !== null}>
        <Stack.Screen name="(app)" />
      </Stack.Protected>
      <Stack.Protected guard={user === null}>
        <Stack.Screen name="sign-in" />
        <Stack.Screen name="sign-up" />
      </Stack.Protected>
    </Stack>
  );
}
