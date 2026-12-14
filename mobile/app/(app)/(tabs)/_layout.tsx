// The tab bar: Train, Programs, Exercises, Profile. index is the Train tab.
import { Tabs } from "expo-router";
import { type SFSymbol, SymbolView } from "expo-symbols";
import type { ColorValue } from "react-native";

import { colors } from "@/theme";

// Tab icon. Shows the filled symbol when the tab is selected.
function tabIcon(outline: SFSymbol, filled: SFSymbol) {
  return ({ color, focused }: { color: ColorValue; focused: boolean }) => (
    <SymbolView name={focused ? filled : outline} tintColor={color} size={24} />
  );
}

export default function TabsLayout() {
  return (
    <Tabs
      screenOptions={{
        // Each screen draws its own large title (src/components/Screen.tsx).
        headerShown: false,
        tabBarActiveTintColor: colors.accent,
        tabBarInactiveTintColor: colors.textTertiary,
        tabBarStyle: {
          backgroundColor: colors.backgroundElevated,
          borderTopColor: colors.separator,
        },
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: "Train",
          tabBarIcon: tabIcon(
            "figure.strengthtraining.traditional",
            "figure.strengthtraining.traditional",
          ),
        }}
      />
      <Tabs.Screen
        name="programs"
        options={{
          title: "Programs",
          tabBarIcon: tabIcon("list.bullet.rectangle", "list.bullet.rectangle.fill"),
        }}
      />
      <Tabs.Screen
        name="exercises"
        options={{ title: "Exercises", tabBarIcon: tabIcon("dumbbell", "dumbbell.fill") }}
      />
      <Tabs.Screen
        name="profile"
        options={{ title: "Profile", tabBarIcon: tabIcon("person", "person.fill") }}
      />
    </Tabs>
  );
}
