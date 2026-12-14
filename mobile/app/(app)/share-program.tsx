// Share a program (a sheet). It lists the user's followers. Send puts the
// program in that person's "Shared with You" list, where they can import a
// copy. The original program is never changed.
import { useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";

import { errorMessage, fetchFollowers, type PublicUser, shareProgram } from "@/api";
import { useAuth } from "@/auth";
import { Card } from "@/components/Card";
import { EmptyState } from "@/components/EmptyState";
import { RowSeparator } from "@/components/ListRow";
import { Screen } from "@/components/Screen";
import { UserRow } from "@/components/UserRow";
import { colors, spacing, typography } from "@/theme";

export default function ShareProgramScreen() {
  const { id, name } = useLocalSearchParams<{ id: string; name: string }>();
  const { token, user } = useAuth();
  const [followers, setFollowers] = useState<PublicUser[] | null>(null); // null = loading
  const [sentTo, setSentTo] = useState<number[]>([]); // ids of the people sent to just now
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (token === null) return;
    fetchFollowers(token)
      .then(setFollowers)
      .catch((caught) => setError(errorMessage(caught)));
  }, [token]);

  async function send(person: PublicUser) {
    if (token === null) return;
    setError(null);
    try {
      await shareProgram(token, Number(id), person.id);
      setSentTo((current) => [...current, person.id]);
    } catch (caught) {
      // Like "You already shared this program with that user."
      setError(errorMessage(caught));
    }
  }

  return (
    <Screen hasHeader>
      <View>
        <Text style={styles.name}>{name}</Text>
        <Text style={styles.subtitle}>
          Each person receives a copy they can import. They cannot change your program.
        </Text>
      </View>

      {followers === null ? (
        error === null ? (
          <ActivityIndicator color={colors.accent} />
        ) : null
      ) : followers.length === 0 ? (
        <Card>
          <EmptyState
            icon="person.2"
            title="Nobody follows you yet"
            message={`You can share with people who follow you. Ask them to find @${user?.username} under Profile → Connections.`}
          />
        </Card>
      ) : (
        <Card>
          {followers.map((person, index) => {
            const wasSent = sentTo.includes(person.id);
            return (
              <View key={person.id}>
                {index > 0 ? <RowSeparator /> : null}
                <UserRow
                  username={person.username}
                  buttonTitle={wasSent ? "Sent" : "Send"}
                  buttonFilled={!wasSent}
                  onPress={wasSent ? undefined : () => send(person)}
                />
              </View>
            );
          })}
        </Card>
      )}

      {error !== null ? <Text style={styles.error}>{error}</Text> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  name: { ...typography.title2, color: colors.textPrimary },
  subtitle: { ...typography.callout, color: colors.textSecondary, marginTop: spacing.xs },
  error: { ...typography.footnote, color: colors.danger, textAlign: "center" },
});
