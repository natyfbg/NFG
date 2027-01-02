import assert from 'node:assert/strict';
import { test } from 'node:test';

import { screenOf } from './links.ts';

const SITE = 'https://qiltsim.com';
const CASES: [string, string][] = [
  ['/session/push/beginner/home', '/session/push?level=beginner&env=home'],
  ['/workouts/goblet-squat', '/exercise/goblet-squat'],
  ['/recipes/banana-protein-pancakes', '/recipe/banana-protein-pancakes'],
  ['/programs/8-week-challenge', '/program/8-week-challenge'],
  [
    '/programs/power-and-size/advanced/gym/upper-a',
    '/program/power-and-size/day?week=0&day=upper-a&level=advanced&env=gym',
  ],
  [
    '/programs/power-and-size/week/3?level=advanced&env=gym&day=upper-a',
    '/program/power-and-size/day?week=3&day=upper-a&level=advanced&env=gym',
  ],
  ['/programs/power-and-size/week/3', '/program/power-and-size'],
];

test('a shared link opens its screen, tapped anywhere', () => {
  for (const [web, screen] of CASES) {
    assert.equal(screenOf(SITE + web), screen);
    assert.equal(screenOf(web), screen);
  }
  assert.equal(screenOf(SITE + '/workouts/plank?utm_source=x#top'), '/exercise/plank');
});

test('everything else stays what it is', () => {
  for (const own of ['/', '/mine', '/session/push', 'qiltsim://google?code=a', `${SITE}/recipes`])
    assert.equal(screenOf(own), own);
  assert.equal(screenOf(SITE + '/coach/iron-garden'), SITE + '/coach/iron-garden'); // the same here
  assert.equal(
    screenOf('https://evil.example/workouts/plank'),
    'https://evil.example/workouts/plank',
  );
});
