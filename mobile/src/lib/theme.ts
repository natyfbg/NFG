/* The app's look: one gold for the main action and where you are, a page's own colour at its
   top (Top.tsx), everything else ink on white. Every colour in the app comes from here, so a
   new gold or background is a change to this file. The letters are in fonts.ts. */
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
  heart: string;
  body: string;
  scrim: string;
};

const light: Colors = {
  bg: '#ffffff',
  surface: '#ffffff',
  inset: '#f0f0ee',
  text: '#141413',
  muted: '#555552',
  border: '#e4e4e1',
  borderStrong: '#cbcbc7',
  gold: '#ffb427',
  goldSoft: '#fff0d6',
  goldText: '#825303',
  onGold: '#171714',
  ink: '#141413',
  onInk: '#ffffff',
  success: '#3f7339',
  successSoft: '#e4efe1',
  danger: '#a83232',
  heart: '#d63a2f',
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
  gold: '#ffb53a',
  goldSoft: '#3d2b14',
  goldText: '#ffc566',
  onGold: '#171714',
  ink: '#f4f3ee',
  onInk: '#171714',
  success: '#7cc072',
  successSoft: '#22331f',
  danger: '#f08a8a',
  heart: '#ff8378',
  body: '#46484b',
  scrim: 'rgba(0,0,0,.6)',
};

/** The floating bar: gold with a dark tile where you are, in both themes, like the site's. A
    little softer in light, where more of the page is honey already. */
export const BAR_GOLD = {
  light: { top: '#ffd17a', gold: '#ffbc42', edge: '#ffe9c0' },
  dark: { top: '#ffcc70', gold: '#ffb532', edge: '#ffe2b3' },
};
export const BAR = {
  ink: '#3f3920',
  tile: '#262521',
  onTile: '#ffffff',
  mark: '#ffb427',
};

/** Muscles on an exercise's page: the ones it works, and the ones that help. */
export const MAP = {
  light: { main: '#e23327', help: '#f0a91c' },
  dark: { main: '#f0453a', help: '#f5b731' },
};

/** Protein, carbs and fat, as on the website: always next to the word, never on its own. */
export const MACRO = {
  light: { protein: '#c8402f', carbs: '#2f7fc1', fat: '#b07812' },
  dark: { protein: '#d85a48', carbs: '#3f86c8', fat: '#c08a1e' },
};

/** How much a muscle was trained lately: a little, well, a lot (My Workouts → Progress). */
export const SETS = {
  light: ['#fadfae', '#f6a92f', '#b66a08'],
  dark: ['#7d5629', '#cf8524', '#ffc15a'],
};

/** Lines and bars in charts: a gold that reads on the card, like the site's. */
export const CHART = {
  light: { line: '#c47c0a', wash: 'rgba(255,180,39,.2)' },
  dark: { line: '#ffb53a', wash: 'rgba(255,181,58,.12)' },
};

export { font } from './fonts';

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

const rgb = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));

const luminance = (parts: number[]) => {
  const [r, g, b] = parts.map((v) => {
    const x = v / 255;
    return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};

/** Text on a block of colour: white, or ink when white would be hard to read. */
export const on = (hex: string) =>
  1.05 / (luminance(rgb(hex)) + 0.05) >= 4.5 ? '#ffffff' : '#141413';

/** The same for food: the meals' colours are paler, so they need more of it. */
export const meal = (hex: string, theme: Theme) => wash(hex, theme, theme.dark ? 0.24 : 0.36);

/** A colour as small text on a card: darkened (or lightened on dark) until it reads well. */
export function legible(hex: string, { c, dark }: Theme): string {
  const under = luminance(rgb(c.surface));
  const toward = dark ? 255 : 0;
  let parts = rgb(hex);
  for (let k = 0.06; k < 1; k += 0.06) {
    const [a, b] = [luminance(parts), under].sort((x, y) => y - x);
    if ((a + 0.05) / (b + 0.05) >= 4.6) break;
    parts = rgb(hex).map((v) => Math.round(v + (toward - v) * k));
  }
  return `rgb(${parts.join(',')})`;
}

const channels = (color: string) =>
  color[0] === '#' ? rgb(color) : (color.match(/\d+/g) ?? []).map(Number);

/** A see-through colour on another one, as one opaque colour. */
export function blend(color: string, under: string, share: number): string {
  const back = channels(under);
  const mixed = channels(color).map((v, i) => Math.round(back[i] + (v - back[i]) * share));
  return `rgb(${mixed.join(',')})`;
}

/** A card's background in its own colour, as strong as the website's (`--tint-split`). */
export function wash(hex: string, { c, dark }: Theme, share = dark ? 0.16 : 0.31): string {
  return blend(hex, c.surface, share);
}

/** The top of a page (Top.tsx): a tint of its colour, or the gold. The same mix as the
    website's (wash_tints in backend/app.py). */
export function topColor(hex: string | undefined, { dark }: Theme): string {
  if (!hex || !/^#[0-9a-f]{6}$/i.test(hex)) return dark ? '#4a2c0b' : '#ffcf76';
  const page = [16, 17, 18];
  const mixed = rgb(hex).map((v, i) =>
    Math.round(dark ? 0.24 * v + 0.03 * 255 + 0.73 * page[i] : 0.32 * v + 0.68 * 255),
  );
  return `rgb(${mixed.join(',')})`;
}

/** A day's colour under white words: a little darker, like the website's. The gold of a core
    day takes more. */
export function shade(hex: string): string {
  const share = luminance(rgb(hex)) > 0.3 ? 0.66 : 0.84;
  return `rgb(${rgb(hex)
    .map((v) => Math.round(v * share))
    .join(',')})`;
}

/** A muscle colour that stays readable on the dark theme (mixed a third toward white). */
export function tint(hex: string, isDark: boolean): string {
  if (!isDark) return hex;
  const n = parseInt(hex.slice(1), 16);
  const up = (v: number) => Math.round(v + (255 - v) * 0.3);
  return `rgb(${up(n >> 16)},${up((n >> 8) & 255)},${up(n & 255)})`;
}
