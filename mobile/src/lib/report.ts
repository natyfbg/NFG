/* Tells us when the app breaks (crash.ts says what): a screen that stops working, at once; the
   whole app closing, at the next start, because there's no time for it then. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import Constants from 'expo-constants';
import * as Updates from 'expo-updates';
import { Platform } from 'react-native';

import { api } from './api';
import { type Crash, sameCrash, whatBroke } from './crash';
import { SYSTEM } from './system';

const KEY = 'qiltsim.crash';
/** More than this from one start says nothing new. */
const MOST = 3;

const version = [Constants.expoConfig?.version, Updates.updateId?.slice(0, 8)]
  .filter(Boolean)
  .join(' · ');
const told: Crash[] = [];
let screen = '';

/** Which screen is open, by its name in the code ("exercise/[slug]"), never which exercise. */
export const onScreen = (name: string) => {
  screen = name;
};

async function send(crash: Crash): Promise<void> {
  await api('/crash', { anonymous: true, body: { ...crash, version, system: SYSTEM } });
}

/** A screen stopped working. Says nothing when there's no signal: the next one will. */
export function tellBroken(error: unknown): void {
  const crash = whatBroke(error, screen);
  if (__DEV__ || told.length >= MOST || told.some((t) => sameCrash(t, crash))) return;
  told.push(crash);
  void send(crash).catch(() => {});
}

/** Once, at the root: send what closed the app last time, and keep it if it happens again. */
export function watchForCrashes(): void {
  if (__DEV__ || Platform.OS === 'web') return;
  const before = ErrorUtils.getGlobalHandler();
  ErrorUtils.setGlobalHandler((error: unknown, fatal?: boolean) => {
    const close = () => before(error, fatal);
    if (!fatal) return close();
    // Written down first, but the app never waits long for it.
    const late = new Promise((done) => setTimeout(done, 500));
    const kept = AsyncStorage.setItem(KEY, JSON.stringify(whatBroke(error, screen, true)));
    void Promise.race([kept, late]).then(close, close);
  });
  void (async () => {
    const kept = await AsyncStorage.getItem(KEY);
    if (!kept) return;
    await send(JSON.parse(kept) as Crash);
    await AsyncStorage.removeItem(KEY);
  })().catch(() => {}); // no signal: at the next start
}
