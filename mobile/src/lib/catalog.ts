/* Finding an exercise among all of them, on the phone: at once, and with no signal. Same
   rules as the website's search (backend/popularity.py). */
import type { Catalog, CatalogEntry } from './types.ts';

const split = (text: string, letters: RegExp) => text.toLowerCase().match(letters) ?? [];

/** The muscles a search names, when it is only that ("chest", "back and abs"). */
function muscles(q: string, words: Catalog['words']): string[] {
  const named = split(q, /[a-z]+/g).filter((w) => w !== 'and' && w !== 'for');
  const groups = named.map((w) => words[w]);
  return groups.every(Boolean) ? groups.flat() : [];
}

/** What was typed, and without its plural ("curls", "presses"). */
export const forms = (word: string) => [
  word,
  ...['s', 'es']
    .filter((end) => word.endsWith(end) && word.length - end.length >= 2)
    .map((end) => word.slice(0, -end.length)),
];
/** "pushup" for Push-Up, "skullcrusher" for Skull Crusher: from the start of a word on. */
const asOne = (name: string, word: string) => {
  const own = split(name, /[a-z0-9]+/g);
  return own.some((_, i) => forms(word).some((f) => own.slice(i).join('').startsWith(f)));
};
const has = (text: string, name: string, word: string) =>
  forms(word).some((f) => text.includes(f)) || asOne(name, word);

/** 0: every typed word starts a word of the name ("bench"); 1: they're in it; 2: neither. */
function nameTier(name: string, q: string): number {
  const typed = split(q, /[a-z0-9]+/g);
  const own = split(name, /[a-z0-9]+/g);
  if (typed.every((w) => own.some((x) => forms(w).some((f) => x.startsWith(f))))) return 0;
  return typed.every((w) => has(name.toLowerCase(), name, w)) ? 1 : 2;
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
    const about = `${x.name} ${x.equipment} ${x.find}`.toLowerCase();
    return typed.every((w) => has(about, x.name, w)) ? nameTier(x.name, q) : -1;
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
