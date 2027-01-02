/* What someone keeps: whatever has a heart, and the workouts they built. One list from the
   server, read by every screen, so a heart or a saved workout shows at once. */
import { queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback } from 'react';
import { Alert } from 'react-native';

import { api } from './api';
import { usePrefs } from './prefs';
import type {
  Catalog,
  Exercise,
  ExerciseDetail,
  HeartedWorkout,
  RecipeList,
  Saved,
  SavedWorkout,
  StartFrom,
} from './types';
import { buzz } from './workout';

const KEY = ['saved'];

export function useSaved() {
  const { level, env } = usePrefs();
  return useQuery({
    queryKey: KEY,
    queryFn: () => api<Saved>('/saved', { query: { level, env } }),
    retry: 1,
    staleTime: 10 * 1000, // it's small, and the website changes it too
  });
}

/** One exercise's page: the page itself, and the workout, which fetches it ahead. */
export const exerciseQuery = (slug: string) =>
  queryOptions({
    queryKey: ['exercise', slug],
    queryFn: () => api<ExerciseDetail>(`/exercises/${slug}`),
  });

/** Every exercise, on the phone: searching and adding one needs no signal. */
export function useCatalog(enabled = true) {
  const { level, units } = usePrefs();
  return useQuery({
    queryKey: ['catalog', level, units],
    enabled,
    staleTime: 6 * 60 * 60 * 1000,
    queryFn: () => api<Catalog>('/catalog', { query: { level, units } }),
  });
}

/** Every recipe, for the same reason. */
export const useRecipes = (enabled = true) =>
  useQuery({
    queryKey: ['recipes'],
    enabled,
    staleTime: 60 * 60 * 1000,
    queryFn: () => api<RecipeList>('/recipes'),
  });

function useChange() {
  const queries = useQueryClient();
  return useCallback(
    async (change: (saved: Saved) => Saved) => {
      await queries.cancelQueries({ queryKey: KEY }); // an older answer mustn't undo this
      if (queries.getQueryData(KEY)) queries.setQueryData<Saved>(KEY, (s) => s && change(s));
      else void queries.invalidateQueries({ queryKey: KEY });
    },
    [queries],
  );
}

export type Hearted =
  | { kind: 'exercises'; exercise: Exercise }
  | { kind: 'workouts'; workout: HeartedWorkout }
  | { kind: 'programs' | 'recipes'; slug: string };

/** Its name on the server, and in `order`. */
const nameOf = (what: Hearted): { kind: string; path: string; slug: string } => {
  if (what.kind === 'exercises')
    return { kind: 'exercise', path: what.kind, slug: what.exercise.slug };
  if (what.kind !== 'workouts')
    return { kind: what.kind.slice(0, -1), path: what.kind, slug: what.slug };
  const { kind, slug } = what.workout;
  return { kind, path: { session: 'sessions', coach: 'coach', day: 'days' }[kind], slug };
};

const sameAs = (a: HeartedWorkout) => (b: HeartedWorkout) => a.kind === b.kind && a.slug === b.slug;

/** Whether it has a heart, and the tap that changes it. Undefined until we know. */
export function useHeart(what: Hearted): { on: boolean; flip: () => void } | undefined {
  const { data } = useSaved();
  const change = useChange();
  const { kind, path, slug } = nameOf(what);
  const name = `${kind}:${slug}`;
  const put = (on: boolean) =>
    change((old) => {
      const others = (old.order ?? []).filter((x) => x !== name);
      const s = { ...old, order: on ? [name, ...others] : others };
      if (what.kind === 'workouts') {
        const rest = (s.hearts ?? []).filter((w) => !sameAs(what.workout)(w));
        return { ...s, hearts: on ? [what.workout, ...rest] : rest };
      }
      if (what.kind !== 'exercises') {
        const rest = (s[what.kind] ?? []).filter((x) => x !== slug);
        return { ...s, [what.kind]: on ? [slug, ...rest] : rest };
      }
      const rest = s.exercises.filter((x) => x.slug !== slug);
      return { ...s, exercises: on ? [brief(what.exercise), ...rest] : rest };
    });
  const { mutate } = useMutation({
    scope: { id: `heart-${name}` }, // two quick taps are sent in order
    mutationFn: (on: boolean) => api(`/saved/${path}/${slug}`, { body: { on } }),
    onMutate: put,
    onError: (error, on) => {
      void put(!on);
      Alert.alert('That didn’t save', error.message);
    },
  });
  if (!data || (what.kind === 'workouts' && !data.hearts)) return undefined;
  const on =
    what.kind === 'exercises'
      ? data.exercises.some((x) => x.slug === slug)
      : what.kind === 'workouts'
        ? !!data.hearts?.some(sameAs(what.workout))
        : !!data[what.kind]?.includes(slug);
  return {
    on,
    flip: () => {
      buzz('tick');
      mutate(!on);
    },
  };
}

/** Just what a list shows, not the whole page of it. */
function brief(x: Exercise): Exercise {
  const { slug, name, level, group, equipment, setting, mechanics, image, works, draft } = x;
  return { slug, name, level, group, equipment, setting, mechanics, image, works, draft };
}

type Item = { key?: string; slug: string; sets?: number; reps?: string; rest?: string };
/** A new workout (from exercises, or a copy of something), or a change to one (`id`). */
export type SaveFrom = StartFrom | { from: 'history'; id: string };
export type Save =
  | { id?: undefined; copy: SaveFrom }
  | { id?: string; title?: string; items: Item[] }
  | { id: string; add: string[] };

export function useSaveWorkout() {
  const change = useChange();
  const queries = useQueryClient();
  return useMutation({
    mutationFn: async (save: Save) => {
      const { id, ...body } = save;
      const path = `/saved/workouts${id ? `/${id}` : ''}`;
      const got = await api<{ workout: SavedWorkout }>(path, {
        body: 'copy' in body ? body.copy : body,
      });
      return got.workout;
    },
    onSuccess: async (workout) => {
      const from: StartFrom = { from: 'saved', id: workout.id };
      void queries.invalidateQueries({ queryKey: ['preview', from] });
      await change((s) => ({
        ...s,
        workouts: [workout, ...s.workouts.filter((w) => w.id !== workout.id)],
      }));
    },
  });
}

export function useDeleteWorkout() {
  const change = useChange();
  return useMutation({
    mutationFn: (id: string) => api(`/saved/workouts/${id}`, { method: 'DELETE' }),
    onSuccess: (_, id) =>
      change((s) => ({ ...s, workouts: s.workouts.filter((w) => w.id !== id) })),
  });
}
