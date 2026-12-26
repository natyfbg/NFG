/* What this phone remembers: level, where you train, units, theme. Members' level and
   setting also go to their account, so the website and the app agree. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, ReactNode, use, useCallback, useEffect, useMemo, useState } from 'react';

export type Level = 'beginner' | 'intermediate' | 'advanced';
export type Env = 'home' | 'hybrid' | 'gym';
export type Units = 'imperial' | 'metric';
export type ThemeChoice = 'system' | 'light' | 'dark';

export type Prefs = {
  level: Level;
  env: Env;
  units: Units;
  theme: ThemeChoice;
  /** A notification when rest ends (alerts.ts). */
  restAlerts: boolean;
  /** The day of the weekly weigh-in reminder, 1 for Sunday; 0 for none. */
  weighInDay: number;
  /** What they train for (GOALS in art/library.ts); "" until they say. */
  goal: string;
  /** Asked for the level, place and goal once (or told not now): Home stops asking. */
  asked: boolean;
};

export const LEVELS: [Level, string][] = [
  ['beginner', 'Beginner'],
  ['intermediate', 'Intermediate'],
  ['advanced', 'Advanced'],
];
export const ENVS: [Env, string][] = [
  ['home', 'Home'],
  ['hybrid', 'Hybrid'],
  ['gym', 'Gym'],
];

const KEY = 'qiltsim.prefs';
const DEFAULTS: Prefs = {
  level: 'beginner',
  env: 'gym',
  units: 'imperial',
  theme: 'system',
  restAlerts: false,
  weighInDay: 0,
  goal: '',
  asked: false,
};

type Value = Prefs & { ready: boolean; set: (next: Partial<Prefs>) => void };

const Context = createContext<Value>({ ...DEFAULTS, ready: false, set: () => {} });

export function PrefsProvider({ children }: { children: ReactNode }) {
  const [prefs, setPrefs] = useState<Prefs>(DEFAULTS);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    AsyncStorage.getItem(KEY)
      .then((raw) => raw && setPrefs({ ...DEFAULTS, ...(JSON.parse(raw) as Partial<Prefs>) }))
      .catch(() => {})
      .finally(() => setReady(true));
  }, []);

  const set = useCallback((next: Partial<Prefs>) => {
    setPrefs((old) => {
      const merged = { ...old, ...next };
      AsyncStorage.setItem(KEY, JSON.stringify(merged)).catch(() => {});
      return merged;
    });
  }, []);

  const value = useMemo(() => ({ ...prefs, ready, set }), [prefs, ready, set]);
  return <Context value={value}>{children}</Context>;
}

export const usePrefs = () => use(Context);
