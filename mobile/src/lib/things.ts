/* Favorites and "Your Own", as rows and cards that look the same whatever they stand for (the
   website's: backend/favorites.py and _own_tiles in backend/app.py). */
import type { Href } from 'expo-router';

import { workoutColor } from './daycolor.ts';
import type { Exercise, ProgramCard, Recipe, Saved, StartFrom } from './types';

export type Group = 'workouts' | 'programs' | 'exercises' | 'recipes';
export const GROUPS: [Group, string][] = [
  ['workouts', 'Workouts'],
  ['programs', 'Programs'],
  ['exercises', 'Exercises'],
  ['recipes', 'Recipes'],
];

export type Thing = {
  /** "session:push", as in `order`. */
  key: string;
  group: Group;
  title: string;
  text: string;
  color: string;
  /** What's on its picture: the first of these it has. */
  picture?: string;
  exercise?: Exercise;
  week?: ProgramCard['week'];
  number?: number;
  drawing?: string;
  to: Href;
  start?: { from: StartFrom; trainKey: string };
  /** A program they're in the middle of. */
  going?: boolean;
  last?: string | null;
};

const dots = (...facts: (string | undefined)[]) => facts.filter(Boolean).join(' · ');
export const exercises = (n: number) => `${n} ${n === 1 ? 'exercise' : 'exercises'}`;
const minutes = (n: number) => (n ? `${n} min` : '');

/** Everything with a heart, the newest first. What's gone since isn't in it. */
export function favorites(
  saved: Saved,
  programs: ProgramCard[],
  recipes: Recipe[],
  setup: { level: string; env: string },
): Thing[] {
  const all: Thing[] = [
    ...(saved.hearts ?? []).map((w): Thing => {
      const [slug, level, env, day] = w.slug.split('~');
      const to: Href = {
        session: { pathname: '/session/[key]' as const, params: { key: w.slug } },
        coach: { pathname: '/coach/[slug]' as const, params: { slug: w.slug } },
        // Week 0: the one that's theirs now.
        day: {
          pathname: '/program/[slug]/day' as const,
          params: { slug, week: '0', day, level, env },
        },
      }[w.kind];
      const from: StartFrom = w.start.from === 'session' ? { ...w.start, ...setup } : w.start;
      const { title, text, color, picture, drawing } = w;
      const start = { from, trainKey: w.train_key };
      return {
        ...{ key: `${w.kind}:${w.slug}`, group: 'workouts', to, start },
        ...{ title, text, color, picture, drawing },
      };
    }),
    ...saved.programs.flatMap((slug) => {
      const p = programs.find((x) => x.slug === slug);
      return p ? [programThing(p)] : [];
    }),
    ...saved.exercises.map((x): Thing => ({
      key: `exercise:${x.slug}`,
      group: 'exercises',
      title: x.name,
      text: dots(x.equipment, x.level),
      color: x.group?.color ?? '',
      exercise: x,
      to: { pathname: '/exercise/[slug]', params: { slug: x.slug } },
    })),
    ...(saved.recipes ?? []).flatMap((slug): Thing[] => {
      const r = recipes.find((x) => x.slug === slug);
      if (!r) return [];
      return [
        {
          key: `recipe:${slug}`,
          group: 'recipes',
          title: r.name,
          text: `${r.kcal} kcal · ${r.protein} g protein`,
          color: r.color,
          number: r.protein,
          to: { pathname: '/recipe/[slug]', params: { slug } },
        },
      ];
    }),
  ];
  const order = saved.order ?? [];
  const at = (t: Thing) => (order.includes(t.key) ? order.indexOf(t.key) : order.length);
  return all.sort((a, b) => at(a) - at(b)); // an older server has no order: kind by kind
}

const programThing = (p: ProgramCard): Thing => ({
  key: `program:${p.slug}`,
  group: 'programs',
  title: p.title,
  text: dots(p.weeks ? `${p.weeks} weeks` : 'Program', p.goal),
  color: p.accent,
  picture: p.picture,
  drawing: 'full-body',
  to: { pathname: '/program/[slug]', params: { slug: p.slug } },
});

/** What they built, workouts and programs: the programs they're in, then the last one changed. */
export function ownThings(saved: Saved | undefined, programs: ProgramCard[]): Thing[] {
  const list: (Thing & { changed: string })[] = [
    ...programs
      .filter((p) => p.own)
      .map((p) => ({
        ...programThing(p),
        text: p.progress?.status || p.facts?.[0] || '',
        picture: undefined,
        week: p.week ?? [],
        going: !!p.progress && !p.progress.finished,
        changed: p.changed ?? '',
      })),
    ...(saved?.workouts ?? []).map((w) => ({
      key: `saved:${w.id}`,
      group: 'workouts' as const,
      title: w.title,
      text: dots(exercises(w.items.length), minutes(w.minutes)),
      color: workoutColor(w.title, w.items) ?? '',
      picture: w.items.find((i) => i.art)?.art,
      drawing: 'full-body',
      to: { pathname: '/mine/[id]' as const, params: { id: w.id } },
      start: w.items.length
        ? { from: { from: 'saved' as const, id: w.id }, trainKey: w.train_key }
        : undefined,
      last: w.last_done,
      changed: w.changed ?? '',
    })),
  ];
  return list.sort(
    (a, b) => Number(!!b.going) - Number(!!a.going) || b.changed.localeCompare(a.changed),
  );
}
