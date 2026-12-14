/**
 * app.config.ts — Expo's settings for the app: its name, icon, splash screen,
 * and the plugins it uses. (A .ts file instead of app.json so it can have
 * comments.) Expo reads it whenever the app is started or built.
 */
import type { ExpoConfig } from "expo/config";

const config: ExpoConfig = {
  // Name shown on the home screen. Also change APP_NAME in src/config.ts.
  name: "Interpolated Strength",
  // Expo's internal identifier for the project.
  slug: "interpolated-strength",
  version: "0.1.0",
  // Phone only. Without this, opening the dev server's address in a browser
  // makes Expo try to build a web version, which fails with
  // 'Unable to resolve "react-native-web"' (web support is not installed).
  platforms: ["ios", "android"],
  orientation: "portrait",
  icon: "./assets/images/icon.png",
  // Lets links such as interpolatedstrength://sign-up open a screen in the app.
  scheme: "interpolatedstrength",
  // Dark mode only (light mode is out of scope).
  userInterfaceStyle: "dark",
  ios: { supportsTablet: false },
  plugins: [
    // File-based screens: every file in app/ is a screen (see app/_layout.tsx).
    "expo-router",
    // The screen shown while the app starts: the app's black background.
    [
      "expo-splash-screen",
      {
        image: "./assets/images/splash-icon.png",
        resizeMode: "contain",
        backgroundColor: "#000000",
      },
    ],
    // Encrypted on-device storage for the login token (see src/auth.tsx).
    "expo-secure-store",
  ],
};

export default config;
