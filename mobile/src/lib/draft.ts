/* A program that's being built: a few short texts, one a day, the same as in the website's
   address (backend/own_programs.py says what they can be). */
import type { OwnDay } from './types';

export type Draft = {
  /** The saved program it changes. */
  of?: string;
  title?: string;
  goal?: string;
  weeks?: number;
  level?: string;
  env?: string;
} & Partial<Record<DayKey, string>>;
type DayKey = `d${0 | 1 | 2 | 3 | 4 | 5 | 6}`;

export const MOST_IN_A_DAY = 15;

/** The draft with another day: "session:push", "mix:chest.back", "saved:<id>", "" for rest. */
export const withDay = (draft: Draft, weekday: number, token: string): Draft => ({
  ...draft,
  [`d${weekday}`]: token,
});

/** A day with exactly these exercises. The ones it had keep their sets; none left is rest. */
export const picks = (day: OwnDay | null, slugs: string[]) =>
  slugs.length
    ? `pick:${day?.base ?? ''}:${[...new Set(slugs)].slice(0, MOST_IN_A_DAY).join('.')}`
    : '';
