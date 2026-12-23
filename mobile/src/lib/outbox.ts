/* Sets logged on this phone that the server hasn't confirmed yet. A gym's signal comes and
   goes: every tick is written here first, shown at once, and sent in order when it can be.
   Pure functions; `useWorkout` does the storing and sending. */
import type { Field, Numbers, Row, Workout } from './types.ts';

export type SetOp = {
  id: string;
  wid: string;
  key: string;
  row: number;
  action: 'log' | 'undo';
  values: Partial<Numbers>;
  units: string;
  done_at: string;
};

const FIELDS: Field[] = ['weight', 'reps', 'seconds', 'minutes'];
const number = (raw: string | undefined) => {
  const n = parseFloat((raw ?? '').replace(',', '.'));
  return Number.isFinite(n) ? n : null;
};

/** The newest tick or undo for a set replaces an older one that hasn't been sent. */
export function enqueue(ops: SetOp[], op: SetOp): SetOp[] {
  const same = (o: SetOp) => o.wid === op.wid && o.key === op.key && o.row === op.row;
  return [...ops.filter((o) => !same(o)), op];
}

function patchRow(row: Row, op: SetOp): Row {
  if (op.action === 'undo') return { ...row, done: false, at: null };
  const used = {} as Record<Field, string>;
  for (const f of FIELDS) used[f] = op.values[f] || row.suggested[f] || '';
  return {
    ...row,
    done: true,
    at: op.done_at,
    weight: used.weight,
    reps: number(used.reps),
    seconds: number(used.seconds),
    minutes: number(used.minutes),
  };
}

/** The workout with one row replaced and the counts worked out again. */
export function withRow(
  workout: Workout,
  key: string,
  index: number,
  change: (row: Row) => Row,
): Workout {
  let done = 0;
  let total = 0;
  const items = workout.items.map((item) => {
    const next =
      item.key === key
        ? { ...item, rows: item.rows.map((r, i) => (i === index ? change(r) : r)) }
        : item;
    const ticked = next.rows.filter((r) => r.done).length;
    done += ticked;
    total += next.rows.length;
    return ticked === next.done && next.total === next.rows.length
      ? next
      : { ...next, done: ticked, total: next.rows.length };
  });
  return { ...workout, items, progress: { done, total } };
}

/** The server's workout with everything still waiting on this phone put back on top. */
export function applyPending(workout: Workout | null, ops: SetOp[]): Workout | null {
  if (!workout) return null;
  return ops
    .filter((op) => op.wid === workout.id)
    .reduce((w, op) => withRow(w, op.key, op.row, (r) => patchRow(r, op)), workout);
}

/** The first exercise with a set left, starting after `from` and coming back around. */
export function nextItem(workout: Workout, from = -1): number {
  const n = workout.items.length;
  for (let step = 1; step <= n; step++) {
    const i = (from + step) % n;
    if (workout.items[i].done < workout.items[i].rows.length) return i;
  }
  return -1;
}

export const clock = (seconds: number) => {
  const s = Math.max(0, Math.round(seconds));
  const h = Math.floor(s / 3600);
  const mm = Math.floor((s % 3600) / 60);
  const ss = String(s % 60).padStart(2, '0');
  return h ? `${h}:${String(mm).padStart(2, '0')}:${ss}` : `${mm}:${ss}`;
};
