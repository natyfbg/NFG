import type { ProgramCard } from './types';

/* The Programs page, as on the website (backend/onboarding.py: PROGRAM_GOALS,
   PROGRAM_FILTERS, program_sections). */
const GOALS: [key: string, title: string, text: string][] = [
  ['lose_fat', 'Lose fat', 'Keep your muscle while the fat comes off.'],
  ['build_muscle', 'Build muscle', 'Get bigger and stronger.'],
  ['recomp', 'Lose fat and build muscle', 'Both at once, eating near maintenance.'],
];
export const PROGRAM_FILTERS: [key: string, label: string][] = [
  ['', 'All'],
  ['lose_fat', 'Lose fat'],
  ['build_muscle', 'Build muscle'],
  ['recomp', 'Both'],
  ['home', 'At home'],
];

/** Home's line, as on the website: six, the ones they're in first. The server has the rest in
    the order that suits them. */
export function homeShelf(all: ProgramCard[]): ProgramCard[] {
  const going = (p: ProgramCard) => Number(!!p.progress && !p.progress.finished);
  return [...all].sort((a, b) => going(b) - going(a)).slice(0, 6);
}

/** `own`: the programs they built, with "Build another" under them (also when it's empty, as
    the ones they're in are under Keep going). */
export type Section = { title: string; text: string; items: ProgramCard[]; own?: boolean };

/** The ones they're in, then a heading per goal, theirs first. With a chip picked, only what
    it asks for. A server from before programs had a goal gives one list without headings. */
export function programSections(all: ProgramCard[], goal: string, picked = ''): Section[] {
  const filled = (list: Section[]) => list.filter((s) => s.items.length);
  if (picked === 'home')
    return filled([{ title: 'At home', text: '', items: all.filter((p) => p.where !== 'gym') }]);
  const going = picked ? [] : all.filter((p) => p.progress && !p.progress.finished);
  const mine = picked ? [] : all.filter((p) => p.own);
  const rest = all.filter((p) => !going.includes(p) && !mine.includes(p));
  const order = [...GOALS].sort((a, b) => Number(b[0] === goal) - Number(a[0] === goal));
  const groups = order
    .filter(([key]) => !picked || key === picked)
    .map(([key, title, text]) => ({
      title,
      text,
      items: rest.filter((p) => p.goal_key === key),
    }));
  const found = filled([{ title: 'Keep going', text: '', items: going }, ...groups]);
  if (mine.length) {
    const items = mine.filter((p) => !going.includes(p));
    found.splice(going.length ? 1 : 0, 0, { title: 'Your own', text: '', items, own: true });
  }
  if (picked) return found;
  const other = rest.filter((p) => !GOALS.some(([key]) => key === p.goal_key));
  const shown = (list: Section[]) => list.filter((s) => s.own || s.items.length);
  return shown([...found, { title: found.length ? 'More programs' : '', text: '', items: other }]);
}
