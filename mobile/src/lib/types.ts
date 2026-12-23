/* What /api/v1 sends (backend/api.py). */
export type Group = { key: string; label: string; color: string };
export type Works = { primary: string[]; secondary: string[] };

export type Exercise = {
  slug: string;
  name: string;
  level: string;
  group: Group | null;
  equipment: string;
  setting: string;
  mechanics: string;
  image: string;
  works: Works;
  draft: boolean;
};

export type ExerciseDetail = Exercise & {
  summary: string;
  muscles: { primary: Group[]; secondary: Group[] };
  setup: string[];
  steps: string[];
  breathing: string;
  cues: string[];
  mistakes: string[];
  safety: string[];
  videos: { key: string; label: string; url: string }[];
  variations: { slug: string; name: string; kind: 'easier' | 'harder' }[];
};

export type ExercisePage = { items: Exercise[]; total: number; page: number; pages: number };

export type Library = {
  groups: (Group & { count: number })[];
  goals: { key: string; label: string }[];
};

export type Focus = { key: string; label: string };
export type SessionCard = {
  key: string;
  split: string;
  label: string;
  color: string;
  covers: string;
  exercises: number;
  minutes: number;
  focuses: Focus[];
};

export type SwapOption = {
  slug: string;
  name: string;
  tier: 'original' | 'easier' | 'swaps' | 'harder' | 'more';
  tag: string;
  used: boolean;
};
export type SessionItem = Exercise & {
  slot: string;
  sets: number;
  reps: string;
  rest: string;
  note: string;
  added_by: string;
  swapped_from: string;
  options: SwapOption[];
};
export type Session = {
  key: string;
  label: string;
  covers: string;
  split: Group;
  focuses: Focus[];
  level: string;
  env: string;
  any_setting: boolean;
  purpose: { name: string; text: string };
  warmup: { minutes: number; items: { slug: string; name: string; reps: string; note: string }[] };
  main: SessionItem[];
  secondary: SessionItem[];
  minutes: number;
  secondary_minutes: number;
  swapped: number;
  adds: { key: string; label: string; on: boolean }[];
  train_key: string;
};

export type Kind = 'weight_reps' | 'reps' | 'seconds' | 'weight_seconds' | 'minutes';
export type Field = 'weight' | 'reps' | 'seconds' | 'minutes';
export type Numbers = Record<Field, string>;

export type Row = {
  done: boolean;
  weight: string;
  weight_kg: number | null;
  reps: number | null;
  seconds: number | null;
  minutes: number | null;
  at: string | null;
  suggested: Numbers;
};
export type WorkoutItem = {
  key: string;
  slug: string;
  name: string;
  group: Group | null;
  kind: Kind;
  role: string;
  target: { sets: number; reps: string };
  rest_seconds: number;
  note: string;
  works: Works;
  done: number;
  total: number;
  last_time: string;
  rows: Row[];
};
export type Source = {
  kind?: string;
  key?: string;
  label?: string;
  warmup?: { slug: string; name: string; reps: string }[];
};
export type Workout = {
  id: string;
  title: string;
  source: Source;
  started_at: string;
  units: string;
  unit: string;
  progress: { done: number; total: number };
  current: number;
  items: WorkoutItem[];
};

export type HistoryEntry = {
  id: string;
  title: string;
  date: string;
  minutes: number;
  sets: number;
  exercises: number;
  volume: string;
  bests: number;
  groups: string[];
};
export type HistoryPage = { items: HistoryEntry[]; before: string | null };
export type FinishedWorkout = HistoryEntry & {
  items: {
    key: string;
    slug: string;
    name: string;
    group: Group | null;
    best: boolean;
    sets: { text: string }[];
  }[];
  personal_bests: { slug: string; name: string; type: string; text: string }[];
  skipped: string[];
};

export type ExerciseHistory = {
  count: number;
  last_date: string;
  last_text: string;
  best_text: string;
  best_date: string;
  e1rm: string;
  recent: { date: string; sets: string; session_id: string }[];
} | null;

export type Me = {
  kind: 'guest' | 'member';
  username?: string;
  email?: string;
  training_profile?: { level?: string | null; env?: string | null };
};
