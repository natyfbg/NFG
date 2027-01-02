import type { ProgramCard } from './types';

/* Train, as on the website (backend/onboarding.py: PROGRAM_GOALS, PROGRAM_FILTERS, filters_of,
   train_order). */
const GOALS = ['lose_fat', 'build_muscle', 'recomp'];
export const PROGRAM_FILTERS: [key: string, label: string][] = [
  ['', 'All'],
  ['lose_fat', 'Lose Fat'],
  ['build_muscle', 'Build Muscle'],
  ['recomp', 'Both'],
  ['home', 'At Home'],
];

const going = (p: ProgramCard) => Number(!!p.progress && !p.progress.finished);

/** Home's line, as on the website: six, the ones they're in first. The server has the rest in
    the order that suits them. */
export function homeShelf(all: ProgramCard[]): ProgramCard[] {
  return [...all].sort((a, b) => going(b) - going(a)).slice(0, 6);
}

/** The programs on Train: the ones they're in, then the ones for their goal; with a chip picked
    only what it asks for. One they built themselves is in the page's first row instead. */
export function trainPrograms(all: ProgramCard[], goal: string, picked = ''): ProgramCard[] {
  const order = [...GOALS].sort((a, b) => Number(b === goal) - Number(a === goal));
  const place = (p: ProgramCard) => order.indexOf(p.goal_key ?? '') + 1 || order.length + 1;
  const fits = (p: ProgramCard) =>
    !picked || (picked === 'home' ? p.where !== 'gym' : p.goal_key === picked);
  return all
    .filter((p) => !p.own && fits(p))
    .sort((a, b) => going(b) - going(a) || place(a) - place(b));
}
