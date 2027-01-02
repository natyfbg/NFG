/* Supersets and circuits: exercises done one set at a time, in turn. The same words and the
   same turns as the website (backend/training.py: together_text, current_index). */
import { spaced } from './format.ts';

type Mate = { together?: number };
type Turn = Mate & { done: number; rows: unknown[] };

/** The ones done together with item `i`, itself included; [] when it's on its own, also
    when the others were taken out of the workout. */
export function matesOf<M extends Mate>(items: M[], i: number): M[] {
  const mates = items[i]?.together ? items.filter((x) => x.together === items[i].together) : [];
  return mates.length > 1 ? mates : [];
}

/** A day's exercises in the cards they're shown in: every superset or circuit on its own, the
    others in one card until the next. `from` is where a card starts. */
export function blocks<M extends Mate>(items: M[]): { from: number; items: M[] }[] {
  const out: { from: number; items: M[] }[] = [];
  items.forEach((item, i) => {
    const last = out[out.length - 1];
    if (last && (last.items[0].together || 0) === (item.together || 0)) last.items.push(item);
    else out.push({ from: i, items: [item] });
  });
  return out;
}

/** Whether item `i` goes with the one before it: their cards are joined. */
export const joined = (items: Mate[], i: number) =>
  !!items[i]?.together && items[i].together === items[i - 1]?.together;

/** The line over them: ["Circuit", "3 rounds, rest 90 s after each"]. */
export function togetherText(count: number, rounds: number, typed: string): [string, string] {
  const rest = spaced(typed);
  if (count === 2)
    return ['Superset', rest ? `One set of each, then rest ${rest}` : 'One set of each'];
  const many = `${rounds} round${rounds === 1 ? '' : 's'}`;
  return ['Circuit', rest ? `${many}, rest ${rest} after each` : many];
}

/** Item `i`, or the one of its superset or circuit whose turn it is: where a workout opens. */
export function yourTurn(items: Turn[], i: number): number {
  const last = items.findLastIndex((x) => x.together && x.together === items[i].together);
  const next = last < 0 ? -1 : turn(items, last);
  return next < 0 ? i : next;
}

/** Whose turn it is among the ones done with item `i`: the fewest sets done, going round from
    the one after it. -1 when it's on its own or they're all done. `justDone` counts a set of
    `i` that isn't in `items` yet. */
export function turn(items: Turn[], i: number, justDone = 0): number {
  const group = items[i]?.together;
  if (!group) return -1;
  let best = -1;
  let least = Infinity;
  for (let step = 1; step <= items.length; step++) {
    const n = (i + step) % items.length;
    const done = items[n].done + (n === i ? justDone : 0);
    if (items[n].together !== group || done >= items[n].rows.length || done >= least) continue;
    [best, least] = [n, done];
  }
  return best;
}
