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

/** The floating bar: gold with a dark tile where you are, in both themes, like the site's. */
export const BAR = {
  top: '#ffd466',
  gold: '#ffc22d',
  edge: '#ffe9ac',
  ink: '#3f3920',
  tile: '#262521',
  onTile: '#ffffff',
  mark: '#ffc21f',
};

/** Muscles on an exercise's page: the ones it works, and the ones that help. */
export const MAP = {
  light: { main: '#e23327', help: '#f0a91c' },
  dark: { main: '#f0453a', help: '#f5b731' },
};

/** The moving figure (the site's --ff- colours); its shirt is the muscle's colour. */
const everyday = {
  skin: '#d8a07a',
  'skin-far': '#b5805e',
  hair: '#2a1e18',
  shorts: '#2f3431',
  'shorts-far': '#1f2321',
  shoe: '#4a4f4c',
  'shoe-far': '#353937',
  metal: '#8b918d',
  iron: '#3f4542',
  'iron-far': '#2f3431',
  'iron-rim': '#737a76',
  pad: '#7b827e',
  frame: '#a3a9a5',
  cable: '#858c88',
  wall: 'rgba(20,20,19,.16)',
  wood: '#c9b18f',
  'wood-top': '#b0956f',
  floor: 'rgba(20,20,19,.2)',
};
export const FIGURE = {
  light: everyday,
  dark: {
    ...everyday,
    shorts: '#4b524e',
    'shorts-far': '#353b38',
    shoe: '#e9e5da',
    'shoe-far': '#b9b5ab',
    metal: '#c4c8c5',
    iron: '#565d59',
    'iron-far': '#3e4441',
    'iron-rim': '#8a918d',
    frame: '#7c837f',
    cable: '#9aa19d',
    wall: 'rgba(255,255,255,.16)',
    wood: '#6b5b45',
    'wood-top': '#857257',
    floor: 'rgba(255,255,255,.22)',
  },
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
export const meal = (hex: string, theme: Theme) => wash(hex, theme, theme.dark ? 0.24 : 0.26);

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

/** A darker step of a colour: 0.26 is a quarter of the way to black. */
export const shade = (hex: string, share: number) =>
  `rgb(${rgb(hex)
    .map((v) => Math.round(v * (1 - share)))
    .join(',')})`;

/** A card's background in its own colour, as strong as the website's (`--tint-split`). */
export function wash(hex: string, { c, dark }: Theme, share = dark ? 0.16 : 0.19): string {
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
