// The app's look: iOS dark-mode colors with a blue accent, text styles, spacing and sizes.
// Screens use these names and not raw numbers, so the whole app stays consistent.
import type { TextStyle } from "react-native";

export const colors = {
  background: "#000000", // behind everything
  backgroundElevated: "#121212", // tab bar
  surface: "#1C1C1E", // cards, rows and text fields
  surfaceElevated: "#2C2C2E", // secondary buttons
  surfacePressed: "#3A3A3C",
  border: "#38383A",
  separator: "#2C2C2E",
  textPrimary: "#FFFFFF",
  textSecondary: "#98989F",
  textTertiary: "#636366",
  accent: "#0A84FF", // iOS system blue
  accentDim: "#0B2A4A", // blue tint behind icons
  onAccent: "#FFFFFF", // text on a blue button
  success: "#30D158",
  danger: "#FF453A",
} as const;

export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
  xxl: 32,
} as const;

export const radius = { sm: 8, md: 12, lg: 16, pill: 999 } as const;

export const layout = {
  screenPadding: 20, // left/right margin of every screen
  controlHeight: 54, // buttons and text fields
} as const;

// The iOS system text styles at their default sizes.
export const typography = {
  largeTitle: { fontSize: 34, fontWeight: "700" },
  title: { fontSize: 28, fontWeight: "700" },
  title2: { fontSize: 22, fontWeight: "700" },
  title3: { fontSize: 20, fontWeight: "600" },
  headline: { fontSize: 17, fontWeight: "600" },
  body: { fontSize: 17, fontWeight: "400" },
  callout: { fontSize: 16, fontWeight: "400" },
  subheadline: { fontSize: 15, fontWeight: "500" },
  footnote: { fontSize: 13, fontWeight: "400" },
  caption: { fontSize: 12, fontWeight: "500" },
} satisfies Record<string, TextStyle>;
