/* Which body drawing shows a set of muscles best, and how close to crop it. Same rules as
   the website: upper body on the man, lower body on the woman, the side that shows more. */
import { BODY } from '../art/body.ts';

export type View = keyof typeof BODY;

/** Muscles without a shape of their own light up the nearest one. */
const NEAREST: Record<string, string> = {
  rotator_cuff: 'rear_delts',
  abductors: 'glutes',
  hip_flexors: 'quads',
};
const LOWER = new Set(['quads', 'hamstrings', 'glutes', 'calves', 'adductors']);

export const drawn = (muscles: string[]) => muscles.map((m) => NEAREST[m] ?? m);

const seen = {} as Record<View, Set<string>>;
for (const view of Object.keys(BODY) as View[]) {
  seen[view] = new Set(BODY[view].flatMap((r) => r.m));
}

export function pickView(primary: string[], secondary: string[] = []): View {
  const main = primary.length ? primary : secondary;
  const legs = main.filter((m) => LOWER.has(m)).length * 2 > main.length;
  const [front, back]: View[] = legs ? ['ff', 'fb'] : ['mf', 'mb'];
  const score = (v: View) =>
    primary.filter((m) => seen[v].has(m)).length * 10 +
    secondary.filter((m) => seen[v].has(m)).length;
  return score(back) > score(front) ? back : front;
}

const UPPER = { mf: '112 262 500 500', mb: '836 262 500 500' } as const;
const LEGS = { ff: '143 660 360 360', fb: '961 650 360 360' } as const;
const CALF = { ff: '143 960 360 360', fb: '961 900 360 360' } as const;
export const WHOLE: Record<View, string> = {
  mf: '42 90 645 1269',
  mb: '758 90 649 1269',
  ff: '-6 -6 655 1445',
  fb: '816 -6 653 1445',
};
const SQUARE: Record<View, string> = {
  mf: '-38 110 800 800',
  mb: '686 110 800 800',
  ff: '-78 60 800 800',
  fb: '742 60 800 800',
};

/** A square crop around the muscles; the whole upper half when nothing is picked out. */
export function cropFor(view: View, primary: string[]): string {
  if (!primary.length || primary.length > 4) return SQUARE[view];
  if (view === 'ff' || view === 'fb') {
    return primary.every((m) => m === 'calves') ? CALF[view] : LEGS[view];
  }
  return primary.some((m) => LOWER.has(m)) ? SQUARE[view] : UPPER[view];
}

/** The paths of a view, joined by how they're coloured, so a figure is three shapes. */
export function layers(view: View, primary: string[], secondary: string[]) {
  const out = { base: '', main: '', support: '' };
  for (const region of BODY[view]) {
    const is = (list: string[]) => region.m.some((m) => list.includes(m));
    out[is(primary) ? 'main' : is(secondary) ? 'support' : 'base'] += region.d;
  }
  return out;
}

/** What each session card lights up (the website's bodyglyphs.py). */
export const SPLIT_MUSCLES: Record<string, { main: string[]; support: string[] }> = {
  push: { main: ['chest', 'front_delts', 'side_delts'], support: ['triceps'] },
  pull: { main: ['lats', 'upper_back', 'traps'], support: ['rear_delts', 'triceps'] },
  lower: { main: ['quads', 'adductors'], support: ['calves'] },
  arms: { main: ['biceps', 'triceps', 'forearms'], support: [] },
  core: { main: ['abs', 'obliques'], support: [] },
  stretch: { main: ['chest', 'abs', 'quads', 'biceps', 'traps'], support: [] },
  'full-body': { main: ['chest', 'front_delts', 'abs', 'quads', 'biceps'], support: ['calves'] },
};
