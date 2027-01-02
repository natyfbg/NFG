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
  /** Someone doing it, for a card (its path on the site); missing from an older server. */
  art?: string;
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
  /** Missing in what an older server or the phone's saved copy gives. */
  guide?: GuideCard[];
  /** The same picture for its own page. */
  art_big?: string;
  /** The flat one, as shapes: shown when the picture can't be fetched. */
  drawing?: Drawing | null;
  moving?: Moving | null;
  videos: { key: string; label: string; url: string }[];
  variations: { slug: string; name: string; kind: 'easier' | 'harder' }[];
  /** More like this one; missing from an older server. */
  like?: Exercise[];
};

/** One card of "How to do it". */
export type GuideCard = { title: string; lines: string[]; tip: string };

/** Someone doing it, as paths; one without a fill is a muscle, in the group's colour. */
export type Drawing = { box: string; paths: { d: string; o: number; fill?: string }[] };
/** The same, moving (tools/figures/move.py; lib/moving.ts plays it). */
export type Moving = {
  size: [number, number];
  /** Goes round and round (running) instead of there and back. */
  round: boolean;
  /** The moment of the still picture. */
  still: number;
  /** One way, or once around. */
  seconds: number;
  /** How wide the clear space around equipment is, both sides together. */
  halo: number;
  /** Colour ("": the exercise's own) and strength; equipment from `body` on. */
  paints: [string, number][];
  body: number;
  /** Every shape's paint. */
  paint: number[];
  /** Shapes to draw at every moment, the farthest first; below 0 (-1 - shape) only the clear
      space around it; 0 instead of a list: the same as before. */
  order: (number[] | 0)[];
  /** Every shape's points (x, y, x, y... or a dot: x, y, radius) at the first moment, then
      how far they move to each next one ("": not at all). */
  points: [number[], ...(number[] | '')[]][];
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
  /** The day it was last trained, "" for not lately; missing from an older server. */
  last?: string;
  train_key?: string;
};

export type SwapOption = {
  slug: string;
  name: string;
  tier: 'original' | 'easier' | 'swaps' | 'harder' | 'more';
  tag: string;
  used: boolean;
};
export type PlanItem = Exercise & { sets: number; reps: string; rest: string; note: string };
export type SessionItem = PlanItem & {
  slot: string;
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
  warmup: { minutes: number; items: { slug: string; name: string; reps: string; note: string }[] };
  main: SessionItem[];
  secondary: SessionItem[];
  minutes: number;
  secondary_minutes: number;
  swapped: number;
  /** Dragged into an order of their own. */
  moved?: boolean;
  adds: { key: string; label: string; on: boolean }[];
  train_key: string;
};

/** What the Muscle Mixer builds. `hits`: the picked muscles an exercise trains. */
export type MixItem = PlanItem & { hits: { main: string[]; also: string[] } };
export type Mix = {
  groups: string[];
  title: string;
  minutes: number;
  tiers: { label: string; items: MixItem[] }[];
  /** Others that fit, not in the workout; missing from an older server. */
  more?: MixItem[];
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
  hint?: string;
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
  /** The superset or circuit it's in: 1, 2, ... (0: none). */
  together?: number;
  works: Works;
  done: number;
  total: number;
  last_time: string;
  /** What to lift today and why, one line; missing from an older server. */
  today?: string;
  rows: Row[];
  /** What can take its place, closest first (missing in a workout an older app saved). */
  swaps?: SwapChoice[];
};
/** Another exercise with all it takes to join the workout, so a swap needs no signal. */
export type SwapChoice = {
  slug: string;
  name: string;
  equipment: string;
  group: Group | null;
  kind: Kind;
  reps: string;
  works: Works;
  suggested: Numbers;
  hint: string;
};
/** An exercise from the whole library, ready to join a workout with no signal. */
export type CatalogEntry = SwapChoice & {
  level: string;
  art?: string;
  /** Where it can be done: home, hybrid, gym. */
  envs: string[];
  /** Its muscle groups; the first `main` of them are what it's for. */
  groups: string[];
  main: number;
  /** Equipment keys ("bodyweight" when it needs none). */
  eq: string[];
  /** When it joined the library (ISO). */
  added: string;
  /** More words a search finds it by: level, movement, tags. */
  find: string;
  sets: number;
  rest: string;
  rest_seconds: number;
};
/** `words`: what people call the muscles ("abs"), as muscle groups. Popular ones first. */
export type Catalog = {
  items: CatalogEntry[];
  words: Record<string, string[]>;
  equipment: { key: string; label: string }[];
  /** For the search over everything: every session and focus, the pages people look for, and
      what a gym writes short ("ohp"). Missing from an older server. */
  sessions?: FoundSession[];
  pages?: FoundPage[];
  short?: Record<string, string>;
};
export type FoundPage = { key: string; name: string; about: string; find: string };
export type FoundSession = {
  key: string;
  name: string;
  about: string;
  short: string;
  split: string;
  color: string;
  /** The whole session, not one of its focuses. */
  full: boolean;
  groups: string[];
  find: string;
  /** One of the coach's workouts, with its slug for a key. */
  coach?: boolean;
};

/* ---- My workouts ---- */
export type SavedItem = {
  key: string;
  slug: string;
  name: string;
  group: Group | null;
  kind: Kind;
  works: Works;
  sets: number;
  reps: string;
  rest: string;
  /** Someone doing it; missing from an older server. */
  art?: string;
};
/** What the Publish sheet starts with, for the admin: `slug` when it's up. */
export type Publishing = {
  slug: string;
  note: string;
  level: string;
  place: string;
  levels: [string, string][];
  places: [string, string][];
  note_max: number;
};
/** One of the coach's workouts (backend/coach.py). */
export type CoachCard = {
  slug: string;
  title: string;
  note: string;
  /** "Push", and its color. */
  day: string;
  day_key: string;
  color: string;
  level: string;
  place: string;
  count: number;
  minutes: number;
  picture: string;
  picture_big: string;
  new: boolean;
  train_key: string;
  /** What the search over everything finds it by. */
  find: string;
};
export type CoachWorkout = CoachCard & {
  /** The coach's first name. */
  by: string;
  items: SavedItem[];
  /** For the admin: may take it back, and his own copy of it to change ("" without one). */
  admin: boolean;
  saved_id: string;
};
export type SavedWorkout = {
  id: string;
  title: string;
  minutes: number;
  last_done: string | null;
  /** Missing from an older server. */
  changed?: string | null;
  train_key: string;
  items: SavedItem[];
  /** Only the admin has it. */
  publish?: Publishing | null;
};
/** A workout with a heart: a session, one of the coach's or a program's day, with what its row
    shows and what Start sends (backend/favorites.py). */
export type HeartedWorkout = {
  kind: 'session' | 'coach' | 'day';
  slug: string;
  title: string;
  text: string;
  color: string;
  /** Its muscles ("push"), where there's no picture. */
  drawing: string;
  picture: string;
  train_key: string;
  start: StartFrom;
};
export type Saved = {
  workouts: SavedWorkout[];
  /** With a heart; missing from an older server, like `order`. */
  hearts?: HeartedWorkout[];
  exercises: Exercise[];
  /** Slugs. */
  programs: string[];
  recipes?: string[];
  /** Everything with a heart, the newest first: "session:push", "exercise:plank". */
  order?: string[];
  /** What they logged lately (slugs). */
  recent: string[];
  rest_options: string[];
};

export type Source = {
  kind?: string;
  key?: string;
  label?: string;
  hub?: string;
  week?: number;
  day?: string;
  level?: string;
  env?: string;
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

/** The website's Start fields: where a workout comes from. */
export type StartFrom =
  | { from: 'session'; p: string; level: string; env: string; add?: string[] }
  | { from: 'exercise'; slug: string }
  | { from: 'saved'; id: string }
  | { from: 'coach'; slug: string }
  | { from: 'empty' }
  | { from: 'mix'; g: string[]; level: string; env: string }
  /** Without a week: the one that's theirs now (a favorite). */
  | { from: 'program'; hub: string; week?: number; day: string; level: string; env: string };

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

/** Sets per muscle over some days: how strongly to colour each one (1 to 3), the parts of the
    body with the most first, and the groups that had none. */
export type MuscleSets = {
  levels: Record<string, number>;
  areas: { label: string; sets: number }[];
  missing: { key: string; label: string }[];
};
export type Best = {
  slug: string;
  name: string;
  label: string;
  text: string;
  gain: string;
  date: string;
  exercise: Exercise | null;
};
/** My workouts → Progress. `days`: every day with a workout, and which one. `month` is a
    week's worth of the last four. */
export type Trained = {
  total: number;
  days: Record<string, string>;
  weeks_in_a_row: number;
  muscles: Record<'week' | 'month', MuscleSets>;
  bests: Best[];
};

export type ExerciseHistory = {
  count: number;
  last_date: string;
  last_text: string;
  best_text: string;
  best_date: string;
  e1rm: string;
  /** What the chart shows for each workout, oldest first: "Top weight", in lb. */
  metric: string;
  unit: string;
  chart: { values: number[]; labels: string[] };
  recent: { date: string; sets: string; session_id: string }[];
} | null;

export type Me = {
  kind: 'guest' | 'member';
  username?: string;
  email?: string;
  member_since?: string | null;
  /** The connected account's address, "" for none; missing from an older server. */
  apple?: string;
  google?: string;
  has_password?: boolean;
  is_admin?: boolean;
  training_profile?: { level?: string | null; env?: string | null; goal?: string | null };
};

/* ---- programs ---- */
export type ProgramCard = {
  slug: string;
  title: string;
  goal: string;
  summary: string;
  accent: string;
  weeks: number | null;
  days_per_week: number[];
  session_minutes: number | string | null;
  category?: string;
  /** Its heading on Train, where it's for ("" both), and what its card says;
      missing from an older server. */
  goal_key?: string;
  where?: string;
  facts?: string[];
  /** What kind of week, what for and where, in the words of the filters; missing from an
      older server. */
  tags?: string[];
  /** What the search over everything finds it by, beside its title and summary. */
  find?: string;
  /** The one that suits their goal. */
  for_you?: boolean;
  /** One they built themselves; missing from an older server. */
  own?: boolean;
  changed?: string | null;
  /** Its poster: the days of a week (`day` 0: Monday), and someone doing one of its
      exercises. */
  week?: { name: string; color: string; day?: number }[];
  picture?: string;
  progress: {
    status: string;
    percent: number;
    finished: boolean;
    /** When they last did a day of it, and the day that's next; missing from an older server. */
    last?: string;
    next?: TodaysDay | null;
  } | null;
};
export type TodaysDay = {
  week: number;
  day: string;
  name: string;
  /** Its drawing on Home: "push", "full-body", ... */
  split: string;
  color: string;
  exercises: number;
  minutes: number;
  level: string;
  env: string;
  train_key: string;
  /** The day of the week they planned it for (0 is Monday), in a program of their own. */
  weekday?: number | null;
};
export type DayCard = {
  key: string;
  name: string;
  label: string;
  focus: string;
  color: string;
  minutes: number;
  exercises: number;
  /** The first few of them; missing from an older server. */
  names?: string[];
  done: boolean;
};
export type NextDay = (DayCard & { week: number }) | null;
export type Option = { key: string; label: string; hint?: string };
/** A program they're building (lib/own.ts): what the server makes of it so far. */
export type OwnItem = { slug: string; name: string; works: Works; group: Group | null };
export type OwnDay = {
  /** What it is in the draft, and what it was before exercises were added or taken out. */
  token: string;
  base: string;
  name: string;
  color: string;
  minutes: number;
  /** "43 min", or "Your workout". */
  label: string;
  items: OwnItem[];
};
export type OwnView = {
  title: string;
  goal: string;
  weeks: number;
  level: string;
  env: string;
  goals: Option[];
  week_choices: number[];
  days: { weekday: number; name: string; day: OwnDay | null }[];
  count: number;
  sets: { label: string; color: string; sets: number; percent: number }[];
  tip: string;
  /** For one they're in: the week a change starts from. */
  from_week: number;
};

export type Program = {
  slug: string;
  /** One they built themselves. */
  own?: boolean;
  title: string;
  goal: string;
  /** The whole plan, and (`summary`) this setup of it. */
  about?: string;
  summary: string;
  session_minutes?: number | string | null;
  /** "home" or "gym" when it's only for there, and what it takes at home. */
  where?: string;
  kit?: string;
  accent: string;
  level: string;
  env: string;
  levels: Option[];
  envs: Option[];
  progress: {
    total_days: number;
    done_days: number;
    percent: number;
    started: boolean;
    finished: boolean;
  };
  next: NextDay;
  /** How it works. */
  phases?: {
    name: string;
    weeks: [number, number];
    main: string;
    others: string;
    /** What it asks for besides: [["cardio", "20 min"]]. */
    extra?: [string, string][];
    note: string;
  }[];
  rules?: string[];
  weeks: {
    number: number;
    title: string;
    notes: string;
    open: boolean;
    complete: boolean;
    days: DayCard[];
  }[];
};
export type ProgramDay = {
  program: { slug: string; title: string; accent: string };
  level: string;
  env: string;
  week: number;
  week_title: string;
  week_notes: string;
  open: boolean;
  day: DayCard;
  /** Its muscles ("push"); missing from an older server. */
  drawing?: string;
  /** Every day of the week. */
  days?: DayCard[];
  items: {
    exercise: Exercise | null;
    name: string;
    sets: string;
    reps: string;
    rest: string;
    note: string;
    role: string;
    at_home: string;
    /** The superset or circuit it's in: 1, 2, ... (0: none). */
    together?: number;
  }[];
  train_key: string;
  next: NextDay;
};

/* ---- food ---- */
export type Macros = { kcal: number; protein: number; carbs: number; fat: number };
export type Recipe = Macros & {
  slug: string;
  name: string;
  meal: string;
  meal_label: string;
  color: string;
  minutes: number;
  servings: number;
  tags: string[];
  goals: string[];
  /** Grams of protein for every 100 kcal. */
  lean?: number;
  /** What a search looks through: name, ingredients, meal, tags. */
  find?: string;
};
export type RecipeSort = Option & {
  by: 'protein' | 'lean' | 'kcal' | 'carbs' | 'fat' | 'minutes';
  down: boolean;
  unit: string;
};
export type RecipeList = {
  items: Recipe[];
  meals: (Option & { color: string })[];
  tags: Option[];
  /** Missing from an older server. */
  goals?: Option[];
  sorts?: RecipeSort[];
};
export type RecipeDetail = Recipe & {
  summary: string;
  wait: string;
  steps: string[];
  tip: string;
  tag_labels: string[];
  /** `amount` and `item` are its text in two; missing from an older server. */
  ingredients: Record<string, { text: string; note: string; amount?: string; item?: string }[]>;
};
export type FoodEntry = Macros & {
  id: string;
  name: string;
  recipe: string | null;
  servings: number | null;
  /** What this phone called it before the server knew it (diary.ts). */
  client?: string;
};
/** A food someone looked up, its numbers in 100 g (or 100 ml). */
export type Food = {
  id: string;
  name: string;
  brand: string;
  source: 'usda' | 'off';
  unit: 'g' | 'ml';
  per: Macros;
  /** The likeliest first: "1 medium breast", 120. */
  portions: { label: string; amount: number }[];
};
export type FoodDay = {
  date: string;
  targets: (Macros & { goal: string; custom: boolean }) | null;
  totals: Macros;
  remaining: Macros | null;
  entries: FoodEntry[];
  /** The last different things, to add again. */
  recent?: FoodEntry[];
  /** The weekly check: a new target that fits what the scale did. Missing from an older server. */
  check?: WeeklyCheck | null;
};
export type WeeklyCheck = {
  title: string;
  text: string;
  from: number;
  to: number;
  macros: { key: 'protein' | 'carbs' | 'fat'; label: string; from: number; to: number }[];
  /** Goes back to the server with "use it". */
  adjust: number;
  yes: string;
  no: string;
};
export type WeightPeriod = 'month' | 'quarter' | 'year';
export type IntakePeriod = 'week' | 'month' | 'year';
type Ahead = { kcal: number; points: number[]; fat: number[] | null; stopped: boolean };
export type Progress = {
  unit: string;
  today: string;
  weight: { date: string; weight: number; trend: number }[];
  moved: Record<WeightPeriod, string>;
  intake: {
    period: IntakePeriod;
    bars: {
      key: string;
      label: string;
      short: string;
      kcal: number;
      logged: number;
      on_target: boolean | null;
    }[];
    target: number;
    logged_days: number;
    days_on_target: number;
    average_kcal: number;
  } | null;
  /** Weight for each week from now: at the target, and at what they've been eating. */
  projection: { weeks: number; goal: string; target: Ahead; logged: Ahead | null } | null;
  /** How the weekly check stands, in a line. */
  check?: string;
};
export type Calculator = {
  options: { sexes: Option[]; activity: Option[]; goals: Option[] };
  profile: {
    units: Units;
    sex: string;
    age: number;
    activity: string;
    goal: string;
    height_cm: number;
    weight_kg: number;
    height_ft: number;
    height_in: number;
    weight_lb: number;
  } | null;
  targets:
    | (Macros & {
        goal: string;
        custom: boolean;
        tdee: number;
        calculated: Macros;
        /** What the weekly check added to the formula, kcal a day. */
        adjusted?: number;
      })
    | null;
  /** Every goal's targets; missing from an older server. */
  all?: Record<string, Macros & { custom: boolean }>;
};
type Units = 'imperial' | 'metric';
