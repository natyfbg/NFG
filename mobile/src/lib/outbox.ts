/* What this phone still has to tell the server. A gym's signal comes and goes, so every
   tick, every finish and even a whole workout is written here first, shown at once, and
   sent in order when it can be. Pure functions; `workout.tsx` stores and sends.

   - `ops`: ticks, undos, and the finish (or discard) of a workout the server knows.
   - `base`: the server's copy of that workout as last heard. What shows after the app is
     closed and opened with no signal, and what rebuilds the workout if the server closes it
     before the ops arrive (it does after hours without a word).
   - `local`: a workout started with no signal. It stays on the phone until it's finished.
   - `uploads`: finished workouts to send whole. */
import type { Field, FinishedWorkout, Numbers, Row, StartFrom, Workout } from './types.ts';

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
export type EndOp = { id: string; wid: string; action: 'finish' | 'discard'; at: string };
export type Op = SetOp | EndOp;
export type Local = { workout: Workout; start: StartFrom; date: string };
export type Upload = {
  client_id: string;
  start: StartFrom | null;
  workout: Workout;
  finished_at: string;
  date: string;
};
export type Box = {
  ops: Op[];
  base: { workout: Workout; start: StartFrom | null; date: string } | null;
  local: Local | null;
  uploads: Upload[];
};

export const EMPTY: Box = { ops: [], base: null, local: null, uploads: [] };

/** What was saved on the phone, whatever version of the app wrote it. */
export function readBox(raw: string | null): Box {
  if (!raw) return EMPTY;
  try {
    const saved = JSON.parse(raw) as Box | Op[];
    return Array.isArray(saved) ? { ...EMPTY, ops: saved } : { ...EMPTY, ...saved };
  } catch {
    return EMPTY;
  }
}

export const isEnd = (op: Op): op is EndOp => op.action === 'finish' || op.action === 'discard';
const FIELDS: Field[] = ['weight', 'reps', 'seconds', 'minutes'];
const number = (raw: string | undefined) => {
  const n = parseFloat((raw ?? '').replace(',', '.'));
  return Number.isFinite(n) ? n : null;
};

/** The newest tick or undo for a set replaces an older one that hasn't been sent. */
export function enqueue(ops: Op[], op: SetOp): Op[] {
  const same = (o: Op) => !isEnd(o) && o.wid === op.wid && o.key === op.key && o.row === op.row;
  return [...ops.filter((o) => !same(o)), op];
}

/** Ending a workout. A discard also drops its unsent sets. */
export function endOp(ops: Op[], op: EndOp): Op[] {
  const mine = ops.filter((o) => o.wid !== op.wid || (op.action === 'finish' && !isEnd(o)));
  return [...mine, op];
}

export function patchRow(row: Row, op: Pick<SetOp, 'action' | 'values' | 'done_at'>): Row {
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

function recount(workout: Workout): Workout {
  let done = 0;
  let total = 0;
  const items = workout.items.map((item) => {
    const ticked = item.rows.filter((r) => r.done).length;
    done += ticked;
    total += item.rows.length;
    return ticked === item.done && item.total === item.rows.length
      ? item
      : { ...item, done: ticked, total: item.rows.length };
  });
  return { ...workout, items, progress: { done, total } };
}

/** The workout with one row replaced and the counts worked out again. */
export function withRow(
  workout: Workout,
  key: string,
  index: number,
  change: (row: Row) => Row,
): Workout {
  return recount({
    ...workout,
    items: workout.items.map((item) =>
      item.key === key
        ? { ...item, rows: item.rows.map((r, i) => (i === index ? change(r) : r)) }
        : item,
    ),
  });
}

/** One more set for an exercise, or one fewer (never a ticked one, never the last). */
export function withRows(workout: Workout, key: string, action: 'add' | 'remove'): Workout {
  return recount({
    ...workout,
    items: workout.items.map((item) => {
      if (item.key !== key) return item;
      const last = item.rows[item.rows.length - 1];
      if (action === 'remove') {
        return item.rows.length > 1 && !last.done
          ? { ...item, rows: item.rows.slice(0, -1) }
          : item;
      }
      if (item.rows.length >= 12) return item;
      const blank = { done: false, weight: '', weight_kg: null, reps: null, seconds: null };
      return {
        ...item,
        rows: [
          ...item.rows,
          { ...blank, minutes: null, at: null, suggested: last.suggested, hint: last.hint },
        ],
      };
    }),
  });
}

/** The server's workout with everything still waiting on this phone put back on top.
    Null once it was finished or thrown away here. */
export function applyPending(workout: Workout | null, ops: Op[]): Workout | null {
  if (!workout) return null;
  let out = workout;
  for (const op of ops) {
    if (op.wid !== workout.id) continue;
    if (isEnd(op)) return null;
    out = withRow(out, op.key, op.row, (r) => patchRow(r, op));
  }
  return out;
}

/** The workout in progress as this phone sees it. */
export const current = (box: Box): Workout | null =>
  box.local?.workout ?? applyPending(box.base?.workout ?? null, box.ops);

/** What the server says is in progress. A workout with ops still waiting stays: they're
    about it, and it may be needed to send them. */
export function heard(box: Box, workout: Workout | null, date: string): Box {
  const was = box.base;
  if (was && was.workout.id !== workout?.id && box.ops.some((o) => o.wid === was.workout.id)) {
    return box;
  }
  if (!workout) return { ...box, base: null };
  const same = was?.workout.id === workout.id;
  return {
    ...box,
    base: { workout, start: same ? was.start : null, date: same ? was.date : date },
  };
}

/** That workout is over: nothing of it is in progress here any more. */
export const over = (box: Box, wid: string): Box =>
  box.base?.workout.id === wid ? { ...box, base: null } : box;

/** The server ended this workout before its ops arrived: send the whole thing instead. */
export function rescue(box: Box, wid: string, now: string): Box {
  const mine = box.ops.filter((o) => o.wid === wid);
  const rest = { ...box, ops: box.ops.filter((o) => o.wid !== wid) };
  const end = mine.find(isEnd);
  if (end?.action === 'discard' || box.base?.workout.id !== wid) return rest;
  const sets = mine.filter((o): o is SetOp => !isEnd(o));
  const workout = applyPending(box.base.workout, sets);
  if (!workout?.progress.done) return rest;
  const finished_at = end?.at ?? lastSet(workout) ?? now;
  const { start, date } = box.base;
  return {
    ...rest,
    uploads: [...box.uploads, { client_id: wid, start, workout, finished_at, date }],
  };
}

export function lastSet(workout: Workout): string | null {
  const times = workout.items.flatMap((i) => i.rows.map((r) => r.at)).filter((t) => t !== null);
  return times.length ? times.reduce((a, b) => (a > b ? a : b)) : null;
}

/** What POST /workouts/import takes. */
export function importBody(up: Upload): object {
  return {
    ...up.start,
    client_id: up.client_id,
    title: up.workout.title,
    started_at: up.workout.started_at,
    finished_at: up.finished_at,
    date: up.date,
    units: up.workout.units,
    items: up.workout.items.map((item) => ({
      key: item.key,
      slug: item.slug,
      name: item.name,
      reps: item.target.reps,
      note: item.note,
      role: item.role,
      rows: item.rows.map((r) =>
        r.done
          ? {
              done: true,
              weight: r.weight,
              reps: r.reps,
              seconds: r.seconds,
              minutes: r.minutes,
              done_at: r.at,
            }
          : { done: false },
      ),
    })),
  };
}

const setText = (row: Row, unit: string) => {
  const count =
    row.reps !== null ? '' : row.seconds !== null ? `${row.seconds} s` : `${row.minutes} min`;
  if (count) return row.weight ? `${row.weight} ${unit} for ${count}` : count;
  return row.weight ? `${row.weight} ${unit} × ${row.reps}` : `${row.reps} reps`;
};

/** The summary of a workout the server hasn't seen yet (no personal bests: it knows those). */
export function summary(workout: Workout, id: string, finished_at: string): FinishedWorkout {
  const done = workout.items
    .map((item) => ({ item, rows: item.rows.filter((r) => r.done) }))
    .filter((x) => x.rows.length);
  const volume = done
    .flatMap((x) => x.rows)
    .reduce((sum, r) => sum + (number(r.weight) ?? 0) * (r.reps ?? 0), 0);
  const minutes = (Date.parse(finished_at) - Date.parse(workout.started_at)) / 60000;
  const text = String(Math.round(volume)).replace(/\B(?=(\d{3})+$)/g, ',');
  return {
    id,
    title: workout.title,
    date: localDay(new Date(workout.started_at)),
    minutes: Math.max(0, Math.round(minutes)),
    sets: done.reduce((n, x) => n + x.rows.length, 0),
    exercises: done.length,
    volume: volume ? `${text} ${workout.unit}` : '',
    bests: 0,
    groups: [],
    items: done.map(({ item, rows }) => ({
      key: item.key,
      slug: item.slug,
      name: item.name,
      group: item.group,
      best: false,
      sets: rows.map((r) => ({ text: setText(r, workout.unit) })),
    })),
    personal_bests: [],
    skipped: workout.items.filter((i) => !i.rows.some((r) => r.done)).map((i) => i.name),
  };
}

/** The date where the phone is: a late-night workout belongs to that day. */
export const localDay = (d: Date) => {
  const two = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
};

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

/** "0.10.2" is older than "0.11": the oldest app version the server still talks to. */
export function isOlder(version: string, than: string): boolean {
  const a = version.split('.').map(Number);
  const b = than.split('.').map(Number);
  for (let i = 0; i < Math.max(a.length, b.length); i++) {
    if ((a[i] || 0) !== (b[i] || 0)) return (a[i] || 0) < (b[i] || 0);
  }
  return false;
}
