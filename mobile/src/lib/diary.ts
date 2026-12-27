/* What was eaten and weighed, and what of it the server hasn't heard yet. Everything is
   written here first and shown at once; `food.tsx` stores it and sends it in order. Pure
   functions, like outbox.ts for workouts. */
import type { FoodDay, FoodEntry, Macros } from './types.ts';

export type AddOp = { id: string; action: 'add'; date: string; entry: FoodEntry };
export type TakeOp = { id: string; action: 'take'; date: string; entry: string };
export type WeighOp = { id: string; action: 'weigh'; date: string; weight: string; units: string };
export type UnweighOp = { id: string; action: 'unweigh'; date: string };
export type DiaryOp = AddOp | TakeOp | WeighOp | UnweighOp;

const KEYS: (keyof Macros)[] = ['kcal', 'protein', 'carbs', 'fat'];
/** The most one line can hold, as on the server (macros.py ENTRY_LIMITS). */
const MOST: Macros = { kcal: 5000, protein: 400, carbs: 800, fat: 400 };
const ROUND = (n: number) => Math.round(n * 10) / 10;

export function readDiary(raw: string | null): DiaryOp[] {
  try {
    const saved = JSON.parse(raw ?? '[]') as DiaryOp[];
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

/** The number that's more than one line may hold. */
export const tooMuch = (m: Macros) => KEYS.find((k) => m[k] > MOST[k]);

export type Form = Record<keyof Macros | 'name', string>;

/** What someone typed as a line in the log, or what's wrong with it. */
export function typed(form: Form, id: string): FoodEntry | { problem: string } {
  const read = (key: keyof Macros) => {
    const text = form[key].trim().replace(',', '.');
    return text ? Number(text) : null;
  };
  const [kcal, protein, carbs, fat] = KEYS.map(read);
  if ([kcal, protein, carbs, fat].some((n) => n !== null && !(n >= 0)))
    return { problem: 'Numbers only, please.' };
  const all = { protein: protein ?? 0, carbs: carbs ?? 0, fat: fat ?? 0 };
  const entry = {
    kcal: kcal ?? Math.round(all.protein * 4 + all.carbs * 4 + all.fat * 9),
    ...all,
  };
  const over = tooMuch(entry);
  // Left-out calories can add up to more than one line may hold; the server allows that.
  if (over && !(over === 'kcal' && kcal === null))
    return { problem: `That’s a lot for one line: ${MOST[over]} at most. Split it up?` };
  if (!KEYS.some((k) => entry[k])) return { problem: 'Add calories or at least one macro.' };
  return { id, name: form.name.trim() || 'Quick add', recipe: null, servings: null, ...entry };
}

/** Servings of a recipe as a line in the log. */
export const helping = (
  recipe: Macros & { slug: string; name: string },
  servings: number,
  id: string,
): FoodEntry => ({
  id,
  name: recipe.name,
  recipe: recipe.slug,
  servings,
  kcal: Math.round(recipe.kcal * servings),
  protein: ROUND(recipe.protein * servings),
  carbs: ROUND(recipe.carbs * servings),
  fat: ROUND(recipe.fat * servings),
});

/** What to ask the server for: the address, and a body when there is one. */
export function request(op: DiaryOp): [path: string, body?: object] {
  switch (op.action) {
    case 'take':
      return [`/macros/log/${op.entry}`];
    case 'unweigh':
      return [`/macros/weight/${op.date}`];
    case 'weigh':
      return ['/macros/weight', { weight: op.weight, units: op.units, date: op.date }];
    case 'add': {
      const { recipe, servings, name, kcal, protein, carbs, fat } = op.entry;
      const what = recipe ? { recipe, servings } : { name, kcal, protein, carbs, fat };
      return ['/macros/log', { ...what, date: op.date, client_id: op.id }];
    }
  }
}

/** One more thing to tell. `busy` is the one on its way right now: too late to change. */
export function note(ops: DiaryOp[], op: DiaryOp, busy?: string): DiaryOp[] {
  const free = (o: DiaryOp) => o.id !== busy;
  if (op.action === 'take') {
    // Never sent, never happened.
    const left = ops.filter((o) => !(o.action === 'add' && o.id === op.entry && free(o)));
    if (left.length < ops.length) return left;
  }
  if (op.action === 'weigh' || op.action === 'unweigh') {
    const same = (o: DiaryOp) => o.action === 'weigh' && o.date === op.date && free(o);
    const left = ops.filter((o) => !same(o));
    if (op.action === 'unweigh' && left.length < ops.length) return left;
    return [...left, op];
  }
  return [...ops, op];
}

/** The server has it: out of the list. What's to be taken out later goes by its new name. */
export const told = (ops: DiaryOp[], op: DiaryOp, newId?: string): DiaryOp[] =>
  ops
    .filter((o) => o.id !== op.id)
    .map((o) => (newId && o.action === 'take' && o.entry === op.id ? { ...o, entry: newId } : o));

const sum = (a: Macros, b: Macros, sign: 1 | -1): Macros => ({
  kcal: ROUND(a.kcal + sign * b.kcal),
  protein: ROUND(a.protein + sign * b.protein),
  carbs: ROUND(a.carbs + sign * b.carbs),
  fat: ROUND(a.fat + sign * b.fat),
});

/** The day with one more line, or one less. */
export const withEntry = (day: FoodDay, entry: FoodEntry): FoodDay =>
  day.entries.some((e) => e.id === entry.id)
    ? day
    : { ...day, entries: [...day.entries, entry], totals: sum(day.totals, entry, 1) };
export function withoutEntry(day: FoodDay, id: string): FoodDay {
  const gone = day.entries.find((e) => e.id === id);
  if (!gone) return day;
  return {
    ...day,
    entries: day.entries.filter((e) => e !== gone),
    totals: sum(day.totals, gone, -1),
  };
}

/** The day as this phone knows it: the server's, plus what it hasn't heard. */
export function dayNow(day: FoodDay, ops: DiaryOp[]): FoodDay {
  let out = day;
  for (const op of ops) {
    if (op.action === 'take') out = withoutEntry(out, op.entry);
    // (`client`: the server's copy is here already, and the op is about to go.)
    if (op.action === 'add' && op.date === day.date)
      if (!day.entries.some((e) => e.client === op.id)) out = withEntry(out, op.entry);
  }
  return out;
}

/** A day nobody has asked the server about yet, with the targets of the last one known. */
export const blankDay = (date: string, last?: FoodDay): FoodDay => ({
  date,
  targets: last?.targets ?? null,
  totals: { kcal: 0, protein: 0, carbs: 0, fat: 0 },
  remaining: null,
  entries: [],
  recent: last?.recent ?? [],
});

const KG_PER_LB = 0.45359237;

/** 35 to 300 kg, as the server has it. */
export function isWeight(text: string, units: string) {
  const kg = Number(text.replace(',', '.')) * (units === 'metric' ? 1 : KG_PER_LB);
  return kg >= 35 && kg <= 300;
}

/** What was typed, in the units on screen now. */
export function inUnits(op: WeighOp, units: string) {
  const n = Number(op.weight.replace(',', '.'));
  if (op.units === units) return n;
  return units === 'metric' ? n * KG_PER_LB : n / KG_PER_LB;
}

/** Weights of days the server hasn't heard about, and days whose weight is to go. */
export function weighedNow(ops: DiaryOp[]) {
  const set = new Map<string, WeighOp | null>();
  for (const op of ops) {
    if (op.action === 'weigh') set.set(op.date, op);
    if (op.action === 'unweigh') set.set(op.date, null);
  }
  return set;
}
