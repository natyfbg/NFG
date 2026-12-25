/* Finding a recipe on the phone: the website's search, filters and sorts
   (backend/recipes_content.py `pick` and `matches`; static/js/recipes.js). Change all. */
import { forms } from './catalog.ts';
import type { Recipe, RecipeList, RecipeSort } from './types.ts';

/** `fits` isn't a number to sort by: what fits the calories left today, most protein first. */
export const FITS = 'fits';

export type RecipeFilter = {
  q: string;
  meal: string;
  tag: string;
  goal: string;
  sort: string;
  /** Only the ones with a heart. */
  saved: boolean;
};
export const ALL: RecipeFilter = { q: '', meal: '', tag: '', goal: '', sort: '', saved: false };

const PROTEIN: RecipeSort = {
  ...{ key: 'protein', label: '', by: 'protein', down: true, unit: 'g protein' },
};

/** What it's sorted by; the card's big number shows it. */
export const sortOf = (list: RecipeList, sort: string): RecipeSort =>
  list.sorts?.find((s) => s.key === sort) ?? PROTEIN;

/** Today's calories still to eat, when at least one recipe fits in them. */
export function caloriesLeft(
  list: RecipeList | undefined,
  day: { targets: { kcal: number } | null; totals: { kcal: number } } | undefined,
): number | null {
  if (!list?.items.length || !day?.targets) return null;
  const left = Math.round(day.targets.kcal - day.totals.kcal);
  return left >= Math.min(...list.items.map((r) => r.kcal)) ? left : null;
}

export function pick(
  list: RecipeList,
  f: RecipeFilter,
  left: number | null,
  hearts: string[] = [],
): Recipe[] {
  const words = f.q.toLowerCase().split(/\s+/).filter(Boolean);
  const found = list.items.filter(
    (r) =>
      (!f.meal || r.meal === f.meal) &&
      (!f.tag || r.tags.includes(f.tag)) &&
      (!f.goal || r.goals.includes(f.goal)) &&
      (!f.saved || !hearts.length || hearts.includes(r.slug)) &&
      (f.sort !== FITS || left === null || r.kcal <= left) &&
      words.every((w) => forms(w).some((x) => (r.find ?? r.name.toLowerCase()).includes(x))),
  );
  if (!f.sort) return found;
  const { by, down } = sortOf(list, f.sort);
  return found.sort((a, b) => ((a[by] ?? 0) - (b[by] ?? 0)) * (down ? -1 : 1));
}
