/* Continue with Google, through the phone's own browser: the server gives us a page to open
   and a secret to keep; the browser comes back to qiltsim://google with a code (the screen
   app/google.tsx). Signing in takes both, see backend/google_login.py. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useQuery } from '@tanstack/react-query';
import Constants, { ExecutionEnvironment } from 'expo-constants';
import { openAuthSessionAsync } from 'expo-web-browser';
import { Platform } from 'react-native';

import { api } from './api';

export type GoogleVisit = { secret: string; code: string };
export type Version = { min_app_version: string; google?: boolean; app_store?: string };

const BACK = 'qiltsim://google';
const KEY = 'qiltsim.google';

/** What the server is and offers; asked once an hour. */
export const useVersion = () =>
  useQuery({
    queryKey: ['version'],
    staleTime: 60 * 60 * 1000,
    queryFn: () => api<Version>(''),
  });

/** Expo Go on Android can't be opened by our own address, so it would never come back. */
const comesBack =
  Platform.OS !== 'android' || Constants.executionEnvironment !== ExecutionEnvironment.StoreClient;

export const useGoogleOffered = () => !!useVersion().data?.google && comesBack;

/** Opens Google. The rest happens on app/google.tsx: Android opens it by itself from the
    address, an iPhone hands the address back here (returned, for the router). */
export async function openGoogle(): Promise<string | null> {
  const { url, secret } = await api<{ url: string; secret: string }>('/auth/google', {
    method: 'POST',
  });
  await AsyncStorage.setItem(KEY, secret); // the app may be closed while the browser is open
  const back = await openAuthSessionAsync(url, BACK);
  return back.type === 'success' && Platform.OS !== 'android' ? back.url : null;
}

export const googleSecret = async () => (await AsyncStorage.getItem(KEY)) ?? '';
export const forgetGoogle = () => AsyncStorage.removeItem(KEY);
