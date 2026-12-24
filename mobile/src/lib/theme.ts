/* The app's look: one gold for the main action and where you are, everything else ink on
   paper. Muscle colours only appear on the body drawings and small marks. Every colour in
   the app comes from here, so a new gold or background is a change to this file. */
import { useMemo } from 'react';
import { useColorScheme } from 'react-native';

import { usePrefs } from './prefs';

export type Colors = {
  bg: string;
  surface: string;
  inset: string;
  text: string;
  muted: string;
  border: string;
  borderStrong: string;
  gold: string;
  goldSoft: string;
  goldText: string;
  onGold: string;
  ink: string;
  onInk: string;
  success: string;
  successSoft: string;
  danger: string;
  body: string;
  scrim: string;
};

const light: Colors = {
  bg: '#f1f1ef',
  surface: '#ffffff',
  inset: '#ecece9',
  text: '#141413',
  muted: '#575754',
  border: '#e4e4e1',
  borderStrong: '#cbcbc7',
  gold: '#ffc21f',
  goldSoft: '#fff2cc',
  goldText: '#7d5700',
  onGold: '#171714',
  ink: '#141413',
  onInk: '#ffffff',
  success: '#3f7339',
  successSoft: '#e4efe1',
  danger: '#a83232',
  body: '#d2d2ce',
  scrim: 'rgba(16,17,18,.45)',
};

const dark: Colors = {
  bg: '#101112',
  surface: '#1b1c1e',
  inset: '#282a2d',
  text: '#f4f3ee',
  muted: '#b9b7b0',
  border: '#303236',
  borderStrong: '#4b4e53',
  gold: '#ffc233',
  goldSoft: '#3a2f14',
  goldText: '#ffcf5c',
  onGold: '#171714',
  ink: '#f4f3ee',
  onInk: '#171714',
  success: '#7cc072',
  successSoft: '#22331f',
  danger: '#f08a8a',
  body: '#46484b',
  scrim: 'rgba(0,0,0,.6)',
};

export const font = {
  medium: 'Inter_500Medium',
  semi: 'Inter_600SemiBold',
  bold: 'Inter_700Bold',
  heavy: 'Inter_800ExtraBold',
};

export const radius = { sm: 12, md: 16, lg: 20, pill: 999 };
export const gutter = 16;

export type Theme = { c: Colors; dark: boolean };

export function useTheme(): Theme {
  const system = useColorScheme();
  const { theme } = usePrefs();
  const isDark = theme === 'system' ? system === 'dark' : theme === 'dark';
  return isDark ? { c: dark, dark: true } : { c: light, dark: false };
}

/** Styles that depend on the theme: `const s = useStyles(make)`, `make` outside the component. */
export function useStyles<T>(make: (c: Colors) => T): T {
  const { c } = useTheme();
  return useMemo(() => make(c), [c, make]);
}

/** A muscle on a body drawing: a little brighter on dark, like the website's. */
export function vivid(hex: string, isDark: boolean): string {
  if (!isDark) return hex;
  const n = parseInt(hex.slice(1), 16);
  const up = (v: number) => Math.min(255, Math.round(v * 1.28));
  return `rgb(${up(n >> 16)},${up((n >> 8) & 255)},${up(n & 255)})`;
}

/** A card's background in its own colour, as strong as the website's (`--tint-split`). */
export function wash(hex: string, { c, dark }: Theme): string {
  const share = dark ? 0.16 : 0.19;
  const rgb = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const under = rgb(c.surface);
  const mixed = rgb(hex).map((v, i) => Math.round(under[i] + (v - under[i]) * share));
  return `rgb(${mixed.join(',')})`;
}

/** A muscle colour that stays readable on the dark theme (mixed a third toward white). */
export function tint(hex: string, isDark: boolean): string {
  if (!isDark) return hex;
  const n = parseInt(hex.slice(1), 16);
  const up = (v: number) => Math.round(v + (255 - v) * 0.3);
  return `rgb(${up(n >> 16)},${up((n >> 8) & 255)},${up(n & 255)})`;
}
