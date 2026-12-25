/* From a food that was looked up to a line in the log: which amounts to offer, and what an
   amount comes to. The website does the same (backend/nutrition.py `helping`). */
import { tooMuch } from './diary.ts';
import type { Food, FoodEntry, Macros } from './types.ts';

export type Size = {
  key: string;
  label: string;
  /** What one of it weighs, in the food's unit. */
  amount: number;
  /** How many of it to start with. */
  start: string;
};

export function sizes(food: Food): Size[] {
  const ml = food.unit === 'ml';
  const portions = food.portions.map((p, i) => ({
    key: `p${i}`,
    label: `${p.label} (${Math.round(p.amount)} ${food.unit})`,
    amount: p.amount,
    start: '1',
  }));
  return [
    ...portions,
    { key: food.unit, label: ml ? 'Milliliters' : 'Grams', amount: 1, start: '100' },
    ml
      ? { key: 'floz', label: 'Fluid ounces', amount: 29.57, start: '8' }
      : { key: 'oz', label: 'Ounces', amount: 28.35, start: '4' },
  ];
}

/** With its brand in front, unless the name says it already. */
export const fullName = ({ name, brand }: Food) =>
  brand && !name.toLowerCase().includes(brand.toLowerCase()) ? `${brand} ${name}` : name;

const tenth = (n: number) => Math.round(n * 10) / 10;

export function amountOf(
  food: Food,
  size: Size,
  count: string,
): (Macros & { amount: number }) | null {
  const n = Number(count.trim().replace(',', '.'));
  if (!count.trim() || !(n > 0)) return null;
  const amount = n * size.amount;
  const of = (per: number) => tenth((per * amount) / 100);
  const { kcal, protein, carbs, fat } = food.per;
  return {
    amount,
    kcal: Math.round((kcal * amount) / 100),
    protein: of(protein),
    carbs: of(carbs),
    fat: of(fat),
  };
}

export function portionOf(
  food: Food,
  size: Size,
  count: string,
  id: string,
): FoodEntry | { problem: string } {
  const got = amountOf(food, size, count);
  if (!got) return { problem: 'How much did you have?' };
  const { amount, ...macros } = got;
  if (tooMuch(macros)) return { problem: 'That’s a lot for one line. Split it up?' };
  const tail = ` (${Math.round(amount)} ${food.unit})`;
  const name = fullName(food).slice(0, 80 - tail.length) + tail;
  return { id, name, recipe: null, servings: null, ...macros };
}
