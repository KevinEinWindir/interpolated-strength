// Connections screen: find people by username and follow them. Following is
// one way: the people under "Following" can send the user programs, and the
// user can send programs to the people under "Followers".
import { useFocusEffect } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";

import {
  fetchFollowers,
  fetchFollowing,
  followUser,
  type PublicUser,
  searchUsers,
  unfollowUser,
  errorMessage,
} from "@/api";
import { useAuth } from "@/auth";
import { Card } from "@/components/Card";
import { RowSeparator } from "@/components/ListRow";
import { Screen } from "@/components/Screen";
import { SearchField } from "@/components/SearchField";
import { SectionHeader } from "@/components/SectionHeader";
import { UserRow } from "@/components/UserRow";
import { colors, typography } from "@/theme";

export default function ConnectionsScreen() {
  const { token, user } = useAuth();
  const [search, setSearch] = useState("");
  const [results, setResults] = useState<PublicUser[] | null>(null); // null = searching
  const [following, setFollowing] = useState<PublicUser[] | null>(null); // null = loading
  const [followers, setFollowers] = useState<PublicUser[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadLists() {
    if (token === null) return;
    try {
      const [iFollow, followMe] = await Promise.all([fetchFollowing(token), fetchFollowers(token)]);
      setFollowing(iFollow);
      setFollowers(followMe);
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  useFocusEffect(
    useCallback(() => {
      loadLists();
    }, [token]),
  );

  // Search again every time the text changes.
  useEffect(() => {
    if (token === null || search === "") return;
    // Answers can come back out of order while typing ("al" after "ale"). The
    // cleanup at the bottom marks the old search as stale so its answer is ignored.
    let isCurrent = true;
    setResults(null);
    setError(null);
    searchUsers(token, search)
      .then((found) => {
        if (isCurrent) setResults(found);
      })
      .catch((caught) => {
        if (!isCurrent) return;
        setResults([]);
        setError(errorMessage(caught));
      });
    return () => {
      isCurrent = false;
    };
  }, [search, token]);

  async function toggleFollow(person: PublicUser) {
    if (token === null) return;
    setError(null);
    try {
      if (person.is_following) await unfollowUser(token, person.id);
      else await followUser(token, person.id);
      // Flip the button in the search results without searching again.
      setResults((current) =>
        current === null
          ? null
          : current.map((other) =>
              other.id === person.id ? { ...other, is_following: !other.is_following } : other,
            ),
      );
      await loadLists();
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  // A card of users with Follow / Following buttons, or emptyText when there are none.
  function people(list: PublicUser[] | null, emptyText: string) {
    if (list === null) return <ActivityIndicator color={colors.accent} />;
    if (list.length === 0) {
      // After a failed request the error text shows, so skip the empty text.
      return error === null ? <Text style={styles.hint}>{emptyText}</Text> : null;
    }
    return (
      <Card>
        {list.map((person, index) => (
          <View key={person.id}>
            {index > 0 ? <RowSeparator /> : null}
            <UserRow
              username={person.username}
              buttonTitle={person.is_following ? "Following" : "Follow"}
              buttonFilled={!person.is_following}
              onPress={() => toggleFollow(person)}
            />
          </View>
        ))}
      </Card>
    );
  }

  return (
    <Screen hasHeader>
      <Text style={styles.hint}>
        Follow someone to let them share training programs with you. You can share your programs
        with the people who follow you.
      </Text>
      <SearchField
        value={search}
        // Only keep characters a username can have, so every search is a valid one.
        onChangeText={(text) => setSearch(text.replace(/[^A-Za-z0-9_]/g, "").slice(0, 20))}
        placeholder="Find people by username"
      />
      {error !== null ? <Text style={styles.error}>{error}</Text> : null}

      {search !== "" ? (
        people(results, `No username starts with "${search}".`)
      ) : (
        <>
          <SectionHeader title="Following" />
          {people(following, "You are not following anyone yet.")}
          <SectionHeader title="Followers" />
          {people(followers, `Nobody follows you yet. Your username is @${user?.username}.`)}
        </>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  hint: { ...typography.callout, color: colors.textSecondary },
  error: { ...typography.footnote, color: colors.danger, textAlign: "center" },
});
