/* Finding an exercise among all of them, on the phone: at once, and with no signal. Same
   rules as the website's search (backend/popularity.py). */
import { GROUPS } from '../art/mixer.ts';
import type { Catalog, CatalogEntry } from './types.ts';

const LABEL = new Map(GROUPS.map((g) => [g.key as string, g.label.toLowerCase()]));
const split = (text: string, letters: RegExp) => text.toLowerCase().match(letters) ?? [];

/** The muscles a search names, when it is only that ("chest", "back and abs"). */
function muscles(q: string, words: Catalog['words']): string[] {
  const named = split(q, /[a-z]+/g).filter((w) => w !== 'and' && w !== 'for');
  const groups = named.map((w) => words[w]);
  return groups.every(Boolean) ? groups.flat() : [];
}

/** 0: every typed word starts a word of the name ("bench"); 1: they're in it; 2: neither. */
function nameTier(name: string, typed: string[]): number {
  const own = split(name, /[a-z0-9]+/g);
  if (typed.every((w) => own.some((x) => x.startsWith(w)))) return 0;
  return typed.every((w) => name.toLowerCase().includes(w)) ? 1 : 2;
}

export type Find = { q?: string; group?: string; env?: string };

/** What matches, best first; the catalog's own order (popular first) within that. */
export function find({ items, words }: Catalog, { q = '', group, env }: Find): CatalogEntry[] {
  const typed = q.toLowerCase().split(/\s+/).filter(Boolean);
  const wanted = muscles(q, words);
  const tier = (x: CatalogEntry) => {
    if (!typed.length) return 0;
    if (wanted.length) {
      const at = x.groups.findIndex((g) => wanted.includes(g));
      return at < 0 ? -1 : at < x.main ? 0 : 1;
    }
    const about = [x.name, x.equipment, ...x.groups.map((g) => LABEL.get(g) ?? g)]
      .join(' ')
      .toLowerCase();
    return typed.every((w) => about.includes(w)) ? nameTier(x.name, typed) : -1;
  };
  return items
    .filter((x) => !env || x.envs.includes(env))
    .filter((x) => !group || x.groups.slice(0, x.main).includes(group))
    .map((x) => ({ x, tier: tier(x) }))
    .filter((r) => r.tier >= 0)
    .sort((a, b) => a.tier - b.tier)
    .map((r) => r.x);
}
