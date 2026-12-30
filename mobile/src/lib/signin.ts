/* Continue with Apple or Google. Through the phone's own browser: the server gives us a page to
   open and a secret to keep; the browser comes back to qiltsim://apple or qiltsim://google with
   a code (components/SignInBack.tsx). Signing in takes both, see backend/social_login.py. An
   iPhone asks for Apple in a window of its own instead; the rest is the same. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useQuery } from '@tanstack/react-query';
import { AppleAuthenticationScope, signInAsync } from 'expo-apple-authentication';
import Constants, { ExecutionEnvironment } from 'expo-constants';
import { openAuthSessionAsync } from 'expo-web-browser';
import { Platform } from 'react-native';

import { api } from './api';

export type Name = 'apple' | 'google';
export type Visit = { with: Name; secret: string; code: string };
export type Version = {
  min_app_version: string;
  apple?: boolean;
  google?: boolean;
  app_store?: string;
};

export const LABEL: Record<Name, string> = { apple: 'Apple', google: 'Google' };
const ios = Platform.OS === 'ios';
const expoGo = Constants.executionEnvironment === ExecutionEnvironment.StoreClient;
const key = (name: Name) => `qiltsim.${name}`;

/** What the server is and offers; asked once an hour. */
export const useVersion = () =>
  useQuery({
    queryKey: ['version'],
    staleTime: 60 * 60 * 1000,
    queryFn: () => api<Version>(''),
  });

/** The buttons to show: Apple first on an iPhone. None in Expo Go on Android, which can't be
    opened by our own address, so it would never come back. */
export function useOffered(): Name[] {
  const server = useVersion().data;
  if (Platform.OS === 'android' && expoGo) return [];
  const all: Name[] = ios ? ['apple', 'google'] : ['google', 'apple'];
  return all.filter((name) => server?.[name]);
}

/** Asks Apple or Google. What happens next is up to app/apple.tsx and app/google.tsx: Android
    opens them by itself from the address, an iPhone gets the address back here (returned, for
    the router). Null: they changed their mind. */
export async function open(name: Name): Promise<string | null> {
  const visit = await api<{ url: string; secret: string; nonce: string }>(`/auth/${name}`, {
    method: 'POST',
  });
  await AsyncStorage.setItem(key(name), visit.secret); // the app may close while they're away
  // Expo Go is another app to Apple, so there it goes through the browser.
  if (name === 'apple' && ios && !expoGo) return askApple(visit);
  const back = await openAuthSessionAsync(visit.url, `qiltsim://${name}`);
  return back.type === 'success' && Platform.OS !== 'android' ? back.url : null;
}

async function askApple(visit: { secret: string; nonce: string }): Promise<string | null> {
  let given: string | null;
  try {
    given = (
      await signInAsync({
        requestedScopes: [AppleAuthenticationScope.EMAIL],
        nonce: visit.nonce,
      })
    ).authorizationCode;
  } catch (e) {
    if ((e as { code?: string }).code === 'ERR_REQUEST_CANCELED') return null;
    throw new Error('Apple didn’t answer. Try again, or use your password.');
  }
  const { code } = await api<{ code: string }>('/auth/apple/native', {
    body: { secret: visit.secret, authorization_code: given },
  });
  return `qiltsim://apple?code=${encodeURIComponent(code)}`;
}

export const secretFor = async (name: Name) => (await AsyncStorage.getItem(key(name))) ?? '';
export const forgetVisit = (name: Name) => AsyncStorage.removeItem(key(name));
