/* The foods people log every day, on the phone: they show up while someone types, also with no
   signal. Same answers as the server's own list (backend/foods.py `everyday`: change both). */
import { BASICS } from '../art/foods.ts';
import type { Food } from './types.ts';

const split = (text: string) => text.toLowerCase().match(/[a-z0-9]+/g) ?? [];
const same = (a: string, b: string) =>
  a === b || a === `${b}s` || a === `${b}es` || b === `${a}s` || b === `${a}es`;

const LIST = BASICS.map(([id, name, also, [kcal, protein, carbs, fat], portions]) => {
  const words = split(name);
  const food: Food = {
    ...{ id: `usda-${id}`, name, brand: '', source: 'usda', unit: 'g' },
    per: { kcal, protein, carbs, fat },
    portions: portions.map(([label, amount]) => ({ label, amount })),
  };
  return { food, words, head: split(name.split(',')[0]), every: [...words, ...split(also)] };
});

/** Every word typed is one of the food's; the last may be only begun ("chick"). */
export function everyday(typed: string, most = 6): Food[] {
  const asked = split(typed);
  if (!asked.length || typed.trim().length < 2) return [];
  const fits = (word: string, i: number, begun: boolean) =>
    same(word, asked[i]) || (begun && i === asked.length - 1 && word.startsWith(asked[i]));
  const hasAll = (words: string[], begun: boolean) =>
    asked.every((_, i) => words.some((w) => fits(w, i, begun)));
  return LIST.flatMap(({ food, words, head, every }) => {
    const begun = !hasAll(every, false);
    if (begun && !hasAll(every, true)) return [];
    // "potato": the potatoes, then what has it in its name (chips), then what goes by it.
    // A word only begun can't tell chicken from chickpeas: the likelier food goes first.
    const itself = !begun && head.every((w) => asked.some((a) => same(w, a)));
    return [{ food, at: (begun ? 3 : 0) + (itself ? 0 : hasAll(words, begun) ? 1 : 2) }];
  })
    .sort((a, b) => a.at - b.at)
    .slice(0, most)
    .map((x) => x.food);
}
