/* What Home puts first: today's day of a program, or the session that has waited longest, with
   the week under it. The same rules as the website's (backend/next_up.py; change both, one list
   of cases tests both). Worked out here, so it's right with no signal: the server says what was
   trained and when, a workout that hasn't been sent yet counts, and the days go on by themselves. */
import type { ProgramCard, SessionCard, StartFrom, WorkoutItem } from './types';

const BACK = 28;
const MAIN = ['push', 'pull', 'lower'];
const EASY = ['arms', 'core', 'stretch'];
const WORKS: Record<string, [muscles: string[], sets: number]> = {
  push: [['chest', 'upper_chest', 'front_delts', 'side_delts'], 3],
  pull: [['lats', 'upper_back', 'traps'], 3],
  lower: [['quads', 'hamstrings', 'glutes'], 4],
  arms: [['biceps', 'triceps', 'forearms'], 3],
  core: [['abs', 'obliques'], 3],
};
const GONE_QUIET = 14;

export type Last = Record<string, string | undefined>;
type Done = Pick<WorkoutItem, 'done' | 'works' | 'group'>;
type Unsent = { date: string; workout: { items: Done[]; source: { key?: string } } };

/** Whole days from one date to a later one ("2026-12-24" to "2026-12-26" is 2). */
const between = (from: string, to: string) =>
  Math.round((Date.parse(to) - Date.parse(from)) / 864e5);

/** Which kinds of day a workout was, by the sets done. */
export function kindsOf(items: Done[]): string[] {
  const moves = items.filter((i) => i.done && i.group?.key !== 'mobility');
  const kinds = Object.keys(WORKS).filter((kind) => {
    const [muscles, enough] = WORKS[kind];
    const hits = moves.filter((i) => i.works.primary.some((m) => muscles.includes(m)));
    return hits.reduce((n, i) => n + i.done, 0) >= enough;
  });
  const stretched = items.some((i) => i.done && i.group?.key === 'mobility');
  return stretched ? [...kinds, 'stretch'] : kinds;
}

/** The kind of day to do next, or null when this place has none of the main ones. */
export function longestWaiting(last: Last, available: string[], today: string): string | null {
  const waited = (kind: string) => (last[kind] ? between(last[kind], today) : BACK);
  const longest = (kinds: string[]) => kinds.reduce((a, b) => (waited(b) > waited(a) ? b : a)); // the first of equals
  const main = MAIN.filter((k) => available.includes(k));
  if (!main.length) return null;
  const turn = MAIN.indexOf(main.reduce((a, b) => (waited(b) < waited(a) ? b : a))) + 1;
  const pick = longest(
    [...MAIN.slice(turn), ...MAIN.slice(0, turn)].filter((k) => main.includes(k)),
  );
  const easy = EASY.filter((k) => available.includes(k));
  return waited(pick) <= 1 && easy.length ? longest(easy) : pick;
}

/** Whether the program they're in comes first: not once it's been quiet for two weeks while
    they trained on their own. */
export const followsProgram = (ticked: string, days: string[], today: string) =>
  !ticked || between(ticked, today) <= GONE_QUIET || !days.some((d) => d > ticked);

/** "Today", "Yesterday", "8 days ago"; "" for never, or longer than four weeks. */
export function ago(date: string | undefined, today: string): string {
  const n = date ? between(date, today) : -1;
  if (n < 0 || n > BACK) return '';
  return n === 0 ? 'Today' : n === 1 ? 'Yesterday' : `${n} days ago`;
}

/** "Planned for Friday" for a day of a program they built themselves, "" on the day. */
export function planned(weekday: number | null | undefined, today: string): string {
  if (weekday == null || weekday === (new Date(today).getUTCDay() + 6) % 7) return '';
  return `Planned for ${NAMES[weekday]}`;
}

export type WeekDay = { letter: string; name: string; done: boolean; today: boolean };
const NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

/** This week, Monday to Sunday. */
export function weekOf(days: string[], today: string): WeekDay[] {
  const now = new Date(today); // midnight UTC: only used to count days
  const at = (now.getUTCDay() + 6) % 7;
  return NAMES.map((name, i) => {
    const day = new Date(now.getTime() + (i - at) * 864e5).toISOString().slice(0, 10);
    return { letter: name[0], name, done: days.includes(day), today: i === at };
  });
}

export type UpNext = {
  above: string;
  title: string;
  split: string;
  color: string;
  /** Under the name: "6 exercises · 45 min", and why it's this one. */
  meta: string;
  why: string;
  from: StartFrom;
  trainKey: string;
};
export type Sessions = { items: SessionCard[]; days?: string[]; level: string; env: string };

const NOTHING: Sessions = { items: [], level: '', env: '' };
const size = (n: number, minutes: number) =>
  `${n} exercise${n === 1 ? '' : 's'}${minutes ? ` · ${minutes} min` : ''}`;

/** Everything Home shows about it. `next` is null for someone who hasn't trained lately, and
    for a server from before this. */
export function upNext(
  { items, days: known, level, env }: Sessions = NOTHING,
  programs: ProgramCard[],
  unsent: Unsent[],
  today: string,
): { next: UpNext | null; days: string[]; last: Last } {
  const days = [...(known ?? [])];
  const last: Last = Object.fromEntries(items.map((s) => [s.split, s.last]));
  for (const { date, workout } of unsent) {
    days.push(date);
    for (const kind of kindsOf(workout.items)) if (date > (last[kind] ?? '')) last[kind] = date;
  }
  const none = { next: null, days, last };
  if (!known) return none;
  const doneToday = days.includes(today);
  const nextTime = 'Done for today. Next:';

  const going = programs
    .filter((p) => p.progress?.next && !p.progress.finished)
    .sort((a, b) => (b.progress?.last ?? '').localeCompare(a.progress?.last ?? ''))[0];
  const day = going?.progress?.next;
  if (day && followsProgram(going.progress?.last ?? '', days, today)) {
    // Its day is done, but the server doesn't know yet, and only it knows what comes after.
    if (unsent.some((u) => u.workout.source.key === day.train_key)) return none;
    const plan = `${going.title} · week ${day.week}`;
    const next: UpNext = {
      above: doneToday ? nextTime : plan,
      title: day.name,
      split: day.split,
      color: day.color,
      meta: size(day.exercises, day.minutes),
      why: doneToday ? plan : planned(day.weekday, today),
      from: {
        from: 'program',
        hub: going.slug,
        week: day.week,
        day: day.day,
        level: day.level,
        env: day.env,
      },
      trainKey: day.train_key,
    };
    return { next, days, last };
  }
  const kinds = items.map((s) => s.split);
  const kind = days.length ? longestWaiting(last, kinds, today) : null;
  const card = items.find((s) => s.split === kind);
  if (!card?.train_key) return none;
  const when = ago(last[card.split], today);
  const next: UpNext = {
    above: doneToday ? nextTime : 'Next for you',
    title: card.label,
    split: card.split,
    color: card.color,
    meta: size(card.exercises, card.minutes),
    why: when ? `Last trained ${when.toLowerCase()}` : 'Not in the last 4 weeks',
    from: { from: 'session', p: card.key, level, env, add: [] },
    trainKey: card.train_key,
  };
  return { next, days, last };
}
