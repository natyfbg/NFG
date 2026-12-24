/* What a set asks for, and the numbers it logs when you just tick it. */
import type { Field, Kind, Numbers, Row, Source, WorkoutItem } from './types.ts';

export const FIELDS: Record<Kind, Field[]> = {
  weight_reps: ['weight', 'reps'],
  reps: ['reps'],
  seconds: ['seconds'],
  weight_seconds: ['weight', 'seconds'],
  minutes: ['minutes'],
};

export const fieldLabel = (field: Field, unit: string) =>
  ({ weight: unit, reps: 'reps', seconds: 'sec', minutes: 'min' })[field];

export type Typed = Record<string, Partial<Numbers>>;
export const rowId = (item: { key: string }, row: number) => `${item.key}:${row}`;

const logged = (row: Row, field: Field) => {
  const value = row[field];
  return value === null || value === undefined ? '' : String(value);
};

/** What a tick logs for an empty box: this workout's last weight first, then what the
    server suggests (last time's weight, the middle of the range). */
export function hints(item: WorkoutItem, index: number, typed: Typed): Numbers {
  const out = { ...item.rows[index].suggested };
  for (let i = index - 1; i >= 0; i--) {
    const row = item.rows[i];
    const weight = row.done ? logged(row, 'weight') : typed[rowId(item, i)]?.weight;
    if (weight) return { ...out, weight };
  }
  return out;
}

/** The gray text in an empty box: the weight a tick would log, and the range to aim for. */
export function placeholder(item: WorkoutItem, index: number, field: Field, typed: Typed): string {
  if (field === 'weight') return hints(item, index, typed).weight || '–';
  const row = item.rows[index];
  return row.hint || row.suggested[field] || '–';
}

/** The screen a workout came from, to go back to it from its title. */
export function sourcePath(source: Source): string | null {
  const [kind, id] = (source.key ?? '').split(':');
  if (kind === 'session' && id) return `/session/${id}`;
  if (kind === 'exercise' && id) return `/exercise/${id}`;
  if (kind === 'saved' && id) return `/mine/${id}`;
  if (kind === 'program' && source.hub && source.week && source.day) {
    const at = `week=${source.week}&day=${source.day}`;
    return `/program/${source.hub}/day?${at}&level=${source.level ?? ''}&env=${source.env ?? ''}`;
  }
  return null;
}

export function shown(item: WorkoutItem, index: number, field: Field, typed: Typed): string {
  const row = item.rows[index];
  return row.done ? logged(row, field) : (typed[rowId(item, index)]?.[field] ?? '');
}

/** The numbers a tick logs, or the box that still needs one. */
export function toLog(
  item: WorkoutItem,
  index: number,
  typed: Typed,
): { values: Partial<Numbers> } | { missing: Field } {
  const hint = hints(item, index, typed);
  const values: Partial<Numbers> = {};
  for (const field of FIELDS[item.kind]) {
    const value = (typed[rowId(item, index)]?.[field] || hint[field] || '').replace(',', '.');
    if (field !== 'weight' && !(parseFloat(value) > 0)) return { missing: field };
    values[field] = value;
  }
  return { values };
}
