/* The sign-in token, in the phone's keychain (the browser's storage when testing on web). */
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

const KEY = 'qiltsim.token';
const web = Platform.OS === 'web';

export async function loadToken(): Promise<string | null> {
  try {
    return web ? localStorage.getItem(KEY) : await SecureStore.getItemAsync(KEY);
  } catch {
    return null; // a keychain that can't be read is the same as signed out
  }
}

export async function saveToken(value: string | null): Promise<void> {
  try {
    if (web) {
      if (value) localStorage.setItem(KEY, value);
      else localStorage.removeItem(KEY);
    } else if (value) await SecureStore.setItemAsync(KEY, value);
    else await SecureStore.deleteItemAsync(KEY);
  } catch {
    // Still signed in until the app closes.
  }
}
