import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import {
  ago,
  followsProgram,
  kindsOf,
  type Last,
  longestWaiting,
  planned,
  upNext,
  weekOf,
} from './next.ts';
import type { ProgramCard, SessionCard, WorkoutItem } from './types.ts';

type Cases = {
  today: string;
  waiting: { why: string; last: Last; available?: string[]; next: string | null }[];
  kinds: {
    why: string;
    items: { works: string[]; sets: number; stretch?: boolean }[];
    kinds: string[];
  }[];
  program: { why: string; ticked: string; days: string[]; first: boolean }[];
  planned: [number, string][];
  ago: [string, string][];
};
// The website's list: both have to give the same answers.
const file = new URL('../../../backend/tests/next_up_cases.json', import.meta.url);
const cases = JSON.parse(readFileSync(file, 'utf8')) as Cases;
const { today } = cases;
const ALL = ['push', 'pull', 'lower', 'arms', 'core', 'stretch'];

const item = (works: string[], done: number, stretch = false) =>
  ({
    done,
    works: { primary: works, secondary: [] },
    group: { key: stretch ? 'mobility' : 'x' },
  }) as unknown as WorkoutItem;

test('the same answers as the website', () => {
  for (const c of cases.waiting)
    assert.equal(longestWaiting(c.last, c.available ?? ALL, today), c.next, c.why);
  for (const c of cases.kinds)
    assert.deepEqual(kindsOf(c.items.map((i) => item(i.works, i.sets, i.stretch))), c.kinds, c.why);
  for (const c of cases.program)
    assert.equal(followsProgram(c.ticked, c.days, today), c.first, c.why);
  for (const [weekday, text] of cases.planned) assert.equal(planned(weekday, today), text);
  assert.equal(planned(undefined, today), ''); // a coach's program, or an older server
  for (const [date, text] of cases.ago) assert.equal(ago(date, today), text, date);
});

test('the week starts on Monday and ends on Sunday', () => {
  const week = weekOf(['2026-12-21', '2026-12-20', '2026-12-26'], today);
  assert.deepEqual(
    week.map((d) => [d.letter, d.done, d.today]),
    [
      ['M', true, false],
      ['T', false, false],
      ['W', false, false],
      ['T', false, false],
      ['F', false, false],
      ['S', true, true],
      ['S', false, false],
    ],
  );
  assert.equal(weekOf([], '2026-12-27')[6].today, true);
  assert.equal(weekOf([], '2026-12-28')[0].today, true);
});

const sessions = (last: Last, days: string[]) => ({
  level: 'beginner',
  env: 'gym',
  days,
  items: ALL.map(
    (split) =>
      ({
        key: `${split}-day`,
        split,
        label: split,
        color: '#111111',
        covers: '',
        focuses: [],
        exercises: 6,
        minutes: 40,
        last: last[split] ?? '',
        train_key: `session|${split}`,
      }) as SessionCard,
  ),
});
const program = (last: string) =>
  ({
    slug: '8-week-challenge',
    title: '8 Week Challenge',
    progress: {
      status: '',
      percent: 10,
      finished: false,
      last,
      next: {
        week: 3,
        day: 'push',
        name: 'Push',
        split: 'push',
        color: '#222222',
        exercises: 6,
        minutes: 45,
        level: 'beginner',
        env: 'gym',
        train_key: 'program|push',
      },
    },
  }) as unknown as ProgramCard;

test('Home asks for nothing before the first workout, and from an older server', () => {
  assert.equal(upNext(sessions({}, []), [], [], today).next, null);
  const older = { ...sessions({}, []), days: undefined };
  assert.equal(upNext(older, [], [], today).next, null);
});

test('the session that waited longest, with why', () => {
  const s = sessions({ push: '2026-12-24', pull: '2026-12-18' }, ['2026-12-24', '2026-12-18']);
  const { next } = upNext(s, [], [], today);
  assert.equal(next?.title, 'lower');
  assert.equal(next?.above, 'Next for you');
  assert.equal(next?.why, 'Not in the last 4 weeks');
  assert.equal(next?.meta, '6 exercises · 40 min');
  assert.deepEqual(next?.from, {
    from: 'session',
    p: 'lower-day',
    level: 'beginner',
    env: 'gym',
    add: [],
  });
});

test('a workout that waits for a signal counts right away', () => {
  const s = sessions({ push: '2026-12-24', pull: '2026-12-22' }, ['2026-12-24', '2026-12-22']);
  const legs = { date: today, workout: { items: [item(['quads'], 6)], source: { key: 'x' } } };
  const { next, days, last } = upNext(s, [], [legs], today);
  assert.equal(last.lower, today);
  assert.ok(days.includes(today));
  assert.equal(next?.title, 'pull');
  assert.equal(next?.above, 'Done for today. Next:');
  assert.equal(next?.why, 'Last trained 4 days ago');
});

test('the day of a program comes first, until its workout is on its way', () => {
  const s = sessions({ push: '2026-12-24' }, ['2026-12-24']);
  const { next } = upNext(s, [program('2026-12-24')], [], today);
  assert.equal(next?.above, '8 Week Challenge · week 3');
  assert.equal(next?.title, 'Push');
  assert.equal(next?.from.from, 'program');
  const sent = { date: today, workout: { items: [], source: { key: 'program|push' } } };
  assert.equal(upNext(s, [program('2026-12-24')], [sent], today).next, null);
  assert.equal(upNext(s, [program('2026-12-01')], [], today).next?.title, 'pull');
});
