// App-wide settings: the app name and the backend address.
import Constants from "expo-constants";

// The name shown on screen. Change it here and in app.config.ts.
export const APP_NAME = "Interpolated Strength";

// In development the backend runs on the same Mac as Expo's dev server, so I take
// that server's address (hostUri) and use port 8000. "localhost" would not work on
// a real iPhone, because there it means the phone itself.
// Set EXPO_PUBLIC_API_URL in mobile/.env to point the app somewhere else.
function backendUrl(): string {
  if (process.env.EXPO_PUBLIC_API_URL) return process.env.EXPO_PUBLIC_API_URL;
  // "192.168.1.162:8081" -> "192.168.1.162"
  const devServerHost = Constants.expoConfig?.hostUri?.split(":")[0];
  return `http://${devServerHost ?? "localhost"}:8000`;
}

export const API_URL = backendUrl();
