// Who is logged in, shared with every screen through React context (useAuth).
// The token is saved in the phone's keychain (expo-secure-store) so the user stays logged in.
import * as SecureStore from "expo-secure-store";
import { createContext, type ReactNode, useContext, useEffect, useState } from "react";

import {
  ApiError,
  fetchMe,
  login,
  logout,
  register,
  type Session,
  updateUnitSystem,
  type User,
  errorMessage,
} from "@/api";

const TOKEN_KEY = "session-token";

type AuthContextValue = {
  user: User | null; // null when logged out
  token: string | null;
  isStarting: boolean; // true while a saved login is checked at launch
  startupError: string | null; // set when the server could not be reached at launch
  retryStartup: () => void;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, username: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  // Switches lb/kg (Profile tab). Throws if it could not be saved.
  setUnitSystem: (unitSystem: User["unit_system"]) => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isStarting, setIsStarting] = useState(true);
  const [startupError, setStartupError] = useState<string | null>(null);

  // At launch: if a token was saved last time, ask the backend whose it is.
  async function restoreSavedLogin() {
    setIsStarting(true);
    setStartupError(null);
    const savedToken = await SecureStore.getItemAsync(TOKEN_KEY);
    if (savedToken) {
      try {
        setUser(await fetchMe(savedToken));
        setToken(savedToken);
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          // Expired or logged out, so forget it. The user signs in again.
          await SecureStore.deleteItemAsync(TOKEN_KEY);
        } else {
          // Can't reach the server. Keep the token so Retry can check it later.
          setStartupError(errorMessage(error));
        }
      }
    }
    setIsStarting(false);
  }

  // Run once, when the app opens.
  useEffect(() => {
    restoreSavedLogin();
  }, []);

  // Save the token (after login or sign up) and show the app.
  async function startSession(session: Session) {
    await SecureStore.setItemAsync(TOKEN_KEY, session.token);
    setToken(session.token);
    setUser(session.user);
  }

  async function signIn(email: string, password: string) {
    await startSession(await login(email.trim(), password));
  }

  async function signUp(email: string, username: string, password: string) {
    await startSession(await register(email.trim(), username.trim(), password));
  }

  async function signOut() {
    if (token) {
      try {
        await logout(token);
      } catch {
        // Even if the server can't be told, log out on this phone anyway.
      }
    }
    await SecureStore.deleteItemAsync(TOKEN_KEY);
    setToken(null);
    // With user set to null the root layout removes the tabs, so the next
    // user never sees anything the last user loaded.
    setUser(null);
  }

  async function setUnitSystem(unitSystem: User["unit_system"]) {
    if (token === null) return;
    // The backend sends back the updated account. Replacing user redraws every
    // screen, and they convert from kg when they draw, so nothing is reloaded.
    setUser(await updateUnitSystem(token, unitSystem));
  }

  const value: AuthContextValue = {
    user,
    token,
    isStarting,
    startupError,
    retryStartup: restoreSavedLogin,
    signIn,
    signUp,
    signOut,
    setUnitSystem,
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (value === null) throw new Error("useAuth() must be used inside <AuthProvider>");
  return value;
}
