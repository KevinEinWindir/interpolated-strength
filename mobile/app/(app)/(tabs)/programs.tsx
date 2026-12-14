// Programs tab: create a program and see the user's programs. "Shared with You"
// shows up when someone has sent a program, until it's imported or dismissed.
import { router, useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { ActivityIndicator, View } from "react-native";

import { errorMessage, fetchPrograms, fetchShares, type ProgramSummary, type ShareSummary } from "@/api";
import { useAuth } from "@/auth";
import { AppButton } from "@/components/AppButton";
import { Card } from "@/components/Card";
import { EmptyState } from "@/components/EmptyState";
import { ListRow, RowSeparator } from "@/components/ListRow";
import { Screen } from "@/components/Screen";
import { SectionHeader } from "@/components/SectionHeader";
import { plural } from "@/format";
import { colors } from "@/theme";

export default function ProgramsScreen() {
  const { token } = useAuth();
  const [programs, setPrograms] = useState<ProgramSummary[] | null>(null); // null = loading
  const [shares, setShares] = useState<ShareSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    if (token === null) return;
    setError(null);
    try {
      // Send both requests at the same time.
      const [ownPrograms, sharedWithMe] = await Promise.all([
        fetchPrograms(token),
        fetchShares(token),
      ]);
      setPrograms(ownPrograms);
      setShares(sharedWithMe);
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  // Reload every time the tab comes into view (after saving, deleting or importing).
  useFocusEffect(
    useCallback(() => {
      load();
    }, [token]),
  );

  if (error !== null) {
    return (
      <Screen title="Programs">
        <Card>
          <EmptyState
            icon="exclamationmark.triangle"
            title="Couldn't load your programs"
            message={error}
            actionTitle="Try Again"
            onAction={load}
          />
        </Card>
      </Screen>
    );
  }
  if (programs === null) {
    return (
      <Screen title="Programs">
        <ActivityIndicator color={colors.accent} />
      </Screen>
    );
  }

  return (
    <Screen title="Programs">
      <AppButton title="Create Program" onPress={() => router.push("/program-editor")} />

      {shares.length > 0 ? (
        <>
          <SectionHeader title="Shared with You" />
          <Card>
            {shares.map((share, index) => (
              <View key={share.id}>
                {index > 0 ? <RowSeparator /> : null}
                <ListRow
                  icon="tray.and.arrow.down"
                  title={share.program_name}
                  subtitle={`From @${share.sender_username} · ${plural(share.day_count, "day")}`}
                  onPress={() => router.push(`/shared/${share.id}`)}
                />
              </View>
            ))}
          </Card>
        </>
      ) : null}

      <SectionHeader title="My Programs" />
      {programs.length === 0 ? (
        <Card>
          <EmptyState
            icon="list.bullet.rectangle"
            title="No programs yet"
            message="A program is a set of workout days, such as Upper A and Lower A. Create one, set it as active, and the Train tab takes you through it day by day."
          />
        </Card>
      ) : (
        <Card>
          {programs.map((program, index) => (
            <View key={program.id}>
              {index > 0 ? <RowSeparator /> : null}
              <ListRow
                // The active program gets a check icon.
                icon={program.is_active ? "checkmark.circle.fill" : "list.bullet.rectangle"}
                title={program.name}
                subtitle={
                  (program.is_active ? "Active program · " : "") + plural(program.day_count, "day")
                }
                onPress={() => router.push(`/program/${program.id}`)}
              />
            </View>
          ))}
        </Card>
      )}
    </Screen>
  );
}
