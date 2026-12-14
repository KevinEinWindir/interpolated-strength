// Layout for the logged-in part of the app: the tabs and the screens that open
// on top of them. The workout in progress lives here, so it's gone on sign out.
import { router, Stack } from "expo-router";
import { Pressable, Text } from "react-native";

import { ActiveWorkoutProvider } from "@/activeWorkout";
import { colors, typography } from "@/theme";

// Options for a screen that slides up as a sheet with a close button in the top left.
function sheet(title: string, closeTitle = "Cancel") {
  return {
    presentation: "modal" as const,
    title,
    headerLeft: () => (
      <Pressable onPress={() => router.back()} hitSlop={10}>
        <Text style={{ ...typography.body, color: colors.accent }}>{closeTitle}</Text>
      </Pressable>
    ),
  };
}

export default function AppLayout() {
  return (
    <ActiveWorkoutProvider>
      <Stack
        screenOptions={{
          // Nav bar for the screens opened from the tabs.
          headerStyle: { backgroundColor: colors.background },
          headerTintColor: colors.accent, // back arrow
          headerTitleStyle: { color: colors.textPrimary },
          headerShadowVisible: false,
          headerBackTitle: "Back",
          contentStyle: { backgroundColor: colors.background },
        }}
      >
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="exercise/[id]" options={{ title: "Exercise" }} />
        <Stack.Screen name="workout/[id]" options={{ title: "Workout" }} />
        <Stack.Screen name="history" options={{ title: "History" }} />
        <Stack.Screen name="program/[id]" options={{ title: "Program" }} />
        <Stack.Screen name="shared/[id]" options={{ title: "Shared Program" }} />
        <Stack.Screen name="connections" options={{ title: "Connections" }} />
        <Stack.Screen
          name="active-workout"
          // Full screen. Swipe down is off so a workout can't get closed by accident.
          options={{ presentation: "fullScreenModal", headerShown: false, gestureEnabled: false }}
        />
        <Stack.Screen name="program-editor" options={sheet("Program")} />
        <Stack.Screen name="share-program" options={sheet("Share Program", "Done")} />
      </Stack>
    </ActiveWorkoutProvider>
  );
}
