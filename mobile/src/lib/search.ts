/* One search over everything, on the phone: at once, and with no signal. The website's rule
   (backend/one_search.py); backend/tests/search_cases.json tests both. Change both. */
import { find, forms, muscles, nameTier, wordsOf } from './catalog.ts';
import type {
  Catalog,
  CatalogEntry,
  CoachCard,
  FoundPage,
  FoundSession,
  ProgramCard,
  Recipe,
} from './types.ts';

const KINDS = ['pages', 'sessions', 'exercises', 'programs', 'recipes'] as const;
export type Kind = (typeof KINDS)[number];
const KIND_WORDS: Record<Exclude<Kind, 'pages'>, string> = {
  exercises: 'exercise exercises',
  sessions: 'workout workouts session sessions day days routine routines training split',
  programs: 'program programs plan plans',
  recipes: 'recipe recipes meal meals food',
};
const KIND_OF = new Map(
  Object.entries(KIND_WORDS).flatMap(([kind, words]) =>
    words.split(' ').map((w) => [w, kind as Kind] as const),
  ),
);
const SMALL = new Set('a an and at for in my of on or the to with'.split(' '));

/** How many of a kind show: with other kinds beside it, and when it's the only one. */
const FEW: Record<Kind, number> = {
  ...{ pages: 2, sessions: 3, exercises: 4, programs: 5, recipes: 5 },
};
const MANY: Record<Kind, number> = {
  ...{ pages: 4, sessions: 7, exercises: 24, programs: 50, recipes: 24 },
};

export type Everything = { catalog?: Catalog; programs: ProgramCard[]; recipes: Recipe[] };

/** The coach's workouts are found with the sessions (coach_session in one_search.py). */
export const withCoach = (catalog: Catalog, coach: CoachCard[]): Catalog => ({
  ...catalog,
  sessions: [
    ...(catalog.sessions ?? []),
    ...coach.map((w) => ({
      ...{ key: w.slug, coach: true, name: w.title, short: w.title, color: w.color },
      about: ['Coach’s workout', w.day, w.minutes ? `${w.minutes} min` : '']
        .filter(Boolean)
        .join(' · '),
      ...{ split: w.day_key, full: true, groups: [], find: w.find },
    })),
  ],
});
/** Everything of a kind that was found, best first; the page starts with `first` of them. */
export type Group = { first: number } & (
  | { kind: 'pages'; items: FoundPage[] }
  | { kind: 'sessions'; items: FoundSession[] }
  | { kind: 'exercises'; items: CatalogEntry[] }
  | { kind: 'programs'; items: ProgramCard[] }
  | { kind: 'recipes'; items: Recipe[] }
);
export type Found = {
  groups: Group[];
  /** The words looked for, for the page of one kind. */
  q: string;
  /** What it was read as when nothing had the words as typed. */
  instead: string;
};

const typedWords = (q: string) => q.toLowerCase().split(/\s+/).filter(Boolean);

/** The words to look for, and the kind of thing asked for. */
function said(q: string, short: Catalog['short'] = {}): { words: string[]; kind?: Kind } {
  const typed = typedWords(q);
  const kind = typed.map((w) => KIND_OF.get(w)).find(Boolean);
  const words = typed
    .filter((w) => !KIND_OF.has(w) && !SMALL.has(w))
    .flatMap((w) => (Object.hasOwn(short, w) ? short[w].split(' ') : w));
  return { words: words.length || kind ? words : typed, kind };
}

/** Every typed word starts a word of the text; a number is the whole word. */
function fits(text: string, words: string[]): boolean {
  const own = wordsOf(text);
  const typed = wordsOf(words.join(' '));
  const starts = (w: string) =>
    /^\d+$/.test(w) ? own.includes(w) : own.some((o) => forms(w).some((f) => o.startsWith(f)));
  return !!typed.length && typed.every(starts);
}

/** The hits of one kind, best first, and whether there's one in a name. */
type Hits<X> = { items: X[]; named: boolean };

function namedFirst<X>(items: X[], words: string[], name: (x: X) => string): Hits<X> {
  const hit = items.filter((x) => fits(name(x), words));
  return { items: [...hit, ...items.filter((x) => !hit.includes(x))], named: !!hit.length };
}

function sessionsFor(all: FoundSession[], words: string[], groups: string[]): Hits<FoundSession> {
  if (!words.length) return { items: all.filter((s) => s.full), named: true };
  // "back": the whole session for it, and the ones that say so themselves.
  const found = groups.length
    ? all.filter((s) => s.groups.some((g) => groups.includes(g)) && (s.full || fits(s.find, words)))
    : all.filter((s) => fits(s.find, words));
  const place = (s: FoundSession) => 2 * Number(!fits(s.short, words)) + Number(!s.full);
  return {
    items: found.sort((a, b) => place(a) - place(b)),
    named: !!groups.length || found.some((s) => fits(s.name, words)),
  };
}

function findAll(q: string, { catalog, programs, recipes }: Everything): Group[] {
  const { words, kind } = said(q, catalog?.short);
  const typed = words.join(' ');
  const none = { items: [], named: false };
  const found: {
    pages: Hits<FoundPage>;
    sessions: Hits<FoundSession>;
    exercises: Hits<CatalogEntry>;
    programs: Hits<ProgramCard>;
    recipes: Hits<Recipe>;
  } = { pages: none, sessions: none, exercises: none, programs: none, recipes: none };
  const raw = typedWords(q); // "my workouts" is a page, "workouts" a kind of thing
  const pages = (catalog?.pages ?? []).filter((p) => fits(p.find, raw));
  found.pages = namedFirst(pages, raw, (p) => p.name);
  if (words.length) {
    const groups = catalog ? muscles(typed, catalog.words) : [];
    const items = catalog ? find(catalog, { q: typed }) : [];
    const named = !!items.length && nameTier(items[0].name, typed) < 2;
    found.exercises = { items, named: named || !!groups.length };
    found.sessions = sessionsFor(catalog?.sessions ?? [], words, groups);
    const text = (p: ProgramCard) =>
      groups.length
        ? `${p.title} ${p.goal}`
        : `${p.title} ${p.find ?? p.goal} ${named ? '' : p.summary}`;
    found.programs = namedFirst(
      programs.filter((p) => fits(text(p), words)),
      words,
      (p) => p.title,
    );
    if (!groups.length) {
      found.recipes = namedFirst(
        recipes.filter((r) => fits(r.find ?? r.name, words)),
        words,
        (r) => r.name,
      );
    }
  } else if (kind === 'sessions') found.sessions = sessionsFor(catalog?.sessions ?? [], [], []);
  else if (kind === 'exercises') found.exercises = { items: catalog?.items ?? [], named: true };
  else if (kind === 'programs') found.programs = { items: programs, named: true };
  else if (kind === 'recipes') found.recipes = { items: recipes, named: true };

  // A page that was named in full before anything else.
  const first = pages.length && found.pages.items[0].name.toLowerCase() === raw.join(' ');
  const place = (k: Kind) =>
    k === 'pages' && first ? -1 : 2 * Number(k !== kind) + Number(!found[k].named);
  const order = KINDS.filter((k) => found[k].items.length).sort((a, b) => place(a) - place(b));
  const most = order.filter((k) => k !== 'pages').length > 1 ? FEW : MANY;
  return order.map((k) => ({ kind: k, items: found[k].items, first: most[k] }) as Group);
}

export function look(q: string, all: Everything): Found {
  if (!q.trim()) return { groups: [], q: '', instead: '' };
  let groups = findAll(q, all);
  let instead = '';
  if (!groups.length) {
    const { catalog, programs, recipes } = all;
    instead = mend(
      q,
      vocabulary(
        [
          ...(catalog?.items ?? []).map((x) => `${x.name} ${x.equipment} ${x.find}`),
          ...[...(catalog?.pages ?? []), ...(catalog?.sessions ?? [])].map(
            (x) => `${x.name} ${x.find}`,
          ),
          ...programs.map((p) => `${p.title} ${p.find ?? p.goal} ${p.summary}`),
          ...recipes.map((r) => r.find ?? r.name),
        ],
        Object.keys(catalog?.words ?? {}),
      ),
    );
    if (instead) groups = findAll(instead, all);
  }
  return {
    groups,
    q: said(instead || q, all.catalog?.short).words.join(' '),
    instead: groups.length ? instead : '',
  };
}

/* ---- Typing mistakes ---- */

const real = (w: string) => w.length > 3 && /^[a-z]+$/.test(w);

/** Every word there is of four letters or more, and in how many things. */
function vocabulary(texts: string[], names: string[]): Map<string, number> {
  const known = new Map<string, number>();
  const add = (w: string) => real(w) && known.set(w, (known.get(w) ?? 0) + 1);
  for (const text of texts) new Set(wordsOf(text)).forEach(add);
  [...KIND_OF.keys(), ...names].forEach(add);
  return known;
}

/** How many letters are wrong: one missing, one too many, another one, or two swapped. */
export function off(a: string, b: string): number {
  let older: number[] = [];
  let before: number[] = [];
  let row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    [older, before, row] = [before, row, [i]];
    for (let j = 1; j <= b.length; j++) {
      const swap = Number(a[i - 1] !== b[j - 1]);
      let best = Math.min(before[j] + 1, row[j - 1] + 1, before[j - 1] + swap);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        best = Math.min(best, older[j - 2] + 1);
      }
      row.push(best);
    }
  }
  return row[b.length];
}

type Near = { word: string; wrong: number; whole: number; seen: number };
const nearer = (a: Near, b: Near) =>
  a.wrong - b.wrong || a.whole - b.whole || b.seen - a.seen || (a.word < b.word ? -1 : 1);

/** The search with its misspelled words put right, or "" when there's nothing to put right.
    One wrong letter, two in a long word; the first letter is taken as meant. A word may still
    be half typed. */
function mend(q: string, known: Map<string, number>): string {
  let changed = false;
  const out = typedWords(q).map((w) => {
    if (!real(w) || [...known.keys()].some((k) => forms(w).some((f) => k.startsWith(f)))) return w;
    const near: Near[] = [];
    known.forEach((seen, word) => {
      if (word[0] !== w[0]) return;
      const tries =
        w.length < 5 ? [word] : [word, word.slice(0, w.length), word.slice(0, w.length + 1)];
      const wrong = Math.min(...tries.map((t) => off(w, t)));
      if (wrong <= (w.length < 8 ? 1 : 2)) near.push({ word, wrong, whole: off(w, word), seen });
    });
    if (!near.length) return w;
    changed = true;
    return near.sort(nearer)[0].word;
  });
  return changed ? out.join(' ') : '';
}
