/* Which body drawing shows a set of muscles best, and how close to crop it. Same rules as
   the website: upper body on the man, lower body on the woman, the side that shows more. */
import { BODY } from '../art/body.ts';
import { TAPS } from '../art/mixer.ts';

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

/** One side with every muscle under its level (0 to 3: how much it was trained), and the
    parts that aren't muscles. A shape for several muscles takes the most trained one. */
export function levelShapes(side: 'mf' | 'mb', levels: Record<string, number>) {
  const near: Record<string, number> = {};
  for (const [muscle, level] of Object.entries(levels)) {
    const [on] = drawn([muscle]);
    near[on] = Math.max(near[on] ?? 0, level);
  }
  const out = { rest: '', levels: ['', '', '', ''] };
  for (const region of BODY[side]) {
    if (region.m.length) out.levels[Math.max(...region.m.map((m) => near[m] ?? 0))] += region.d;
    else out.rest += region.d;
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
  upper: {
    main: ['chest', 'front_delts', 'side_delts', 'biceps'],
    support: ['triceps', 'forearms'],
  },
  'full-body': { main: ['chest', 'front_delts', 'abs', 'quads', 'biceps'], support: ['calves'] },
};

/* ---- the Muscle Mixer's body ---- */

export type Side = keyof typeof TAPS;

/** Each muscle group's shapes on one side, and the parts that aren't muscles (head, hands). */
export function groupShapes(side: Side): { rest: string; groups: [string, string][] } {
  const group = new Map(TAPS[side].map((t) => [t.i, t.g]));
  const found = new Map<string, string>();
  let rest = '';
  BODY[side].forEach((region, i) => {
    const key = group.get(i);
    if (key) found.set(key, (found.get(key) ?? '') + region.d);
    else rest += region.d;
  });
  return { rest, groups: [...found] };
}

/** How far a point is from a shape (x, y, x, y...); 0 inside it. */
function distance(x: number, y: number, shape: number[]): number {
  let inside = false;
  let best = Infinity;
  const n = shape.length;
  for (let i = 0, j = n - 2; i < n; j = i, i += 2) {
    const [ax, ay, bx, by] = [shape[j], shape[j + 1], shape[i], shape[i + 1]];
    if (ay > y !== by > y && x < ((bx - ax) * (y - ay)) / (by - ay) + ax) inside = !inside;
    const [dx, dy] = [bx - ax, by - ay];
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
    best = Math.min(best, Math.hypot(x - ax - t * dx, y - ay - t * dy));
  }
  return inside ? 0 : best;
}

/** The muscle group a tap means: the one under it, else the nearest within `reach`, so a
    thumb can hit a forearm. In the drawing's own units. */
export function groupAt(side: Side, x: number, y: number, reach: number): string | null {
  let best = reach;
  let key: string | null = null;
  for (const region of TAPS[side]) {
    for (const shape of region.p) {
      const away = distance(x, y, shape);
      if (away < best) [best, key] = [away, region.g];
    }
  }
  return key;
}

/** From a spot on the screen's drawing (width x height, whole figure, centred) to its units. */
export function toFigure(side: Side, x: number, y: number, width: number, height: number) {
  const [left, top, w, h] = WHOLE[side].split(' ').map(Number);
  const scale = Math.min(width / w, height / h);
  return {
    x: left + (x - (width - w * scale) / 2) / scale,
    y: top + (y - (height - h * scale) / 2) / scale,
    scale,
  };
}
