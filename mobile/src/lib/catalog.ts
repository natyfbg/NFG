/* Finding an exercise among all of them, on the phone: at once, and with no signal. Same
   rules as the website's search (backend/popularity.py). */
import type { Catalog, CatalogEntry } from './types.ts';

const split = (text: string, letters: RegExp) => text.toLowerCase().match(letters) ?? [];
export const wordsOf = (text: string): string[] => split(text, /[a-z0-9]+/g);

/** The muscles a search names, when it is only that ("chest", "back and abs"). */
export function muscles(q: string, words: Catalog['words']): string[] {
  const named = split(q, /[a-z]+/g).filter((w) => w !== 'and' && w !== 'for');
  const groups = named.map((w) => words[w]);
  return groups.every(Boolean) ? [...new Set(groups.flat())] : [];
}

/** What was typed, and without its plural ("curls", "presses"; not "press", and not "abs":
    "ab" is in "table" and "about"). */
export const forms = (word: string) => [
  word,
  ...['s', 'es']
    .filter((end) => word.endsWith(end) && !/ss$|^abs$/.test(word) && word.length - end.length >= 2)
    .map((end) => word.slice(0, -end.length)),
];
/** "pushup" for Push-Up, "skullcrusher" for Skull Crusher: from the start of a word on. */
const asOne = (name: string, word: string) => {
  const own = wordsOf(name);
  return own.some((_, i) => forms(word).some((f) => own.slice(i).join('').startsWith(f)));
};
const inName = (name: string, word: string) =>
  forms(word).some((f) => name.toLowerCase().includes(f)) || asOne(name, word);

/** 0: every typed word starts a word of the name ("bench"); 1: they're in it; 2: neither. */
export function nameTier(name: string, q: string): number {
  const typed = wordsOf(q);
  const own = wordsOf(name);
  if (typed.every((w) => own.some((x) => forms(w).some((f) => x.startsWith(f))))) return 0;
  return typed.every((w) => inName(name, w)) ? 1 : 2;
}

export const SORTS = [
  ['popular', 'Popular'],
  ['name', 'A–Z'],
  ['new', 'Newest'],
] as const;

/** What the website's filters ask: "" is any. */
export type Filter = {
  groups: string[];
  eq: string;
  level: string;
  env: string;
  sort: (typeof SORTS)[number][0];
};
export const ANY: Filter = { groups: [], eq: '', level: '', env: '', sort: 'popular' };

/** How many are on, not counting the muscles (those show beside the button). */
export const filtersOn = (f: Filter) =>
  [f.eq, f.level, f.env, f.sort !== 'popular'].filter(Boolean).length;

/** One muscle: the exercises made for it. Several: what works all of them, one of them as
    what it's for. */
const trains = (x: CatalogEntry, groups: string[]) => {
  const main = x.groups.slice(0, x.main);
  if (groups.length < 2) return !groups.length || main.includes(groups[0]);
  return groups.every((g) => x.groups.includes(g)) && groups.some((g) => main.includes(g));
};

type Hit = { x: CatalogEntry; tier: number };

/** What matches, best first; the catalog's own order (popular first) within that. */
export function find(
  { items, words }: Catalog,
  asked: Partial<Filter> & { q?: string },
): CatalogEntry[] {
  const { q = '', groups, eq, level, env, sort } = { ...ANY, ...asked };
  const typed = q.toLowerCase().split(/\s+/).filter(Boolean);
  const wanted = muscles(q, words);
  const tier = (x: CatalogEntry) => {
    if (!typed.length) return 0;
    if (wanted.length) {
      return x.groups.slice(0, x.main).some((g) => wanted.includes(g)) ? 0 : -1;
    }
    // In the name, or the start of a word of the rest ("weight" isn't "bodyweight").
    const about = ` ${wordsOf(`${x.equipment} ${x.find}`).join(' ')}`;
    const said = (w: string) => forms(w).some((f) => about.includes(` ${f}`));
    const madeFor = (w: string) =>
      muscles(w, words).some((g) => x.groups.slice(0, x.main).includes(g));
    return typed.every((w) => said(w) || inName(x.name, w) || madeFor(w))
      ? nameTier(x.name, q)
      : -1;
  };
  const found = items
    .filter((x) => !env || x.envs.includes(env))
    .filter((x) => !eq || x.eq.includes(eq))
    .filter((x) => !level || x.level === level)
    .filter((x) => trains(x, groups))
    .map((x) => ({ x, tier: tier(x) }))
    .filter((r) => r.tier >= 0);
  const byName = (a: Hit, b: Hit) => (a.x.name.toLowerCase() < b.x.name.toLowerCase() ? -1 : 1);
  if (sort === 'name') found.sort(byName);
  else if (sort === 'new') {
    found
      .sort(byName)
      .sort((a, b) => Number(a.x.added < b.x.added) - Number(a.x.added > b.x.added));
  } else found.sort((a, b) => a.tier - b.tier);
  if (groups.length > 1 && sort !== 'new') {
    // The ones made for more of the picked muscles first.
    const main = ({ x }: Hit) => x.groups.slice(0, x.main).filter((g) => groups.includes(g)).length;
    found.sort((a, b) => main(b) - main(a));
  }
  return found.map((r) => r.x);
}
