/* Fixes that come by themselves: the phone asks Expo for a newer version of the screens (not
   of the phone parts, those need a new app) when it opens, and when it comes back after a
   while. A new one waits for the next start, so nothing changes under a workout. */
import * as Updates from 'expo-updates';
import { useEffect } from 'react';
import { AppState } from 'react-native';

const HOUR = 3600 * 1000;

/** Once, at the root. Opening the app asks by itself; this is for one that stays open. */
export function useFreshApp() {
  useEffect(() => {
    if (!Updates.isEnabled) return;
    let asked = Date.now();
    const sub = AppState.addEventListener('change', (state) => {
      if (state !== 'active' || Date.now() - asked < HOUR) return;
      asked = Date.now();
      void (async () => {
        const got = await Updates.checkForUpdateAsync();
        if (got.isAvailable) await Updates.fetchUpdateAsync();
      })().catch(() => {}); // no signal: next time
    });
    return () => sub.remove();
  }, []);
}

/** A new version that's here and waiting, to start it now. */
export function useWaitingUpdate() {
  const { isUpdatePending } = Updates.useUpdates();
  return isUpdatePending ? () => void Updates.reloadAsync().catch(() => {}) : null;
}
