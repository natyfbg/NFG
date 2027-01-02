/* The coach's workouts: one day each, published from a workout he built (backend/coach.py). */
import { queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api, ApiError } from './api';
import type { CoachCard, CoachWorkout } from './types';

const KEY = ['coach'];

/** All of them, the newest first. An older server has none. */
export const useCoach = () =>
  useQuery({
    queryKey: KEY,
    staleTime: 5 * 60 * 1000,
    queryFn: () => api<{ items: CoachCard[] }>('/coach'),
  });

export const coachQuery = (slug: string) =>
  queryOptions({
    queryKey: [...KEY, slug],
    queryFn: () => api<CoachWorkout>(`/coach/${slug}`),
  });

/** "Surprise me": two words nobody has used yet. */
export const useNewName = () =>
  useMutation({ mutationFn: () => api<{ name: string }>('/saved/name') });

/** The server wants the code of the second lock first (backend/second_lock.py), or again. */
export const asksForCode = (error: Error | null) =>
  error instanceof ApiError && ['lock_code', 'wrong_code', 'too_many'].includes(error.code);

/** With a code: that first, then what was asked for. */
async function unlocked<T>(code: string, go: () => Promise<T>): Promise<T> {
  if (code) await api('/admin/code', { body: { code } });
  return go();
}

export type Publish = { id: string; note: string; level: string; place: string; code: string };

/** For the admin: put a saved workout up for everyone, or what changed since. */
export function usePublish() {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: ({ id, code, ...body }: Publish) =>
      unlocked(code, () => api<{ workout: CoachCard }>(`/saved/workouts/${id}/publish`, { body })),
    onSuccess: () => {
      void queries.invalidateQueries({ queryKey: KEY });
      void queries.invalidateQueries({ queryKey: ['saved'] });
    },
  });
}

export function useTakeBack() {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: ({ slug, code }: { slug: string; code: string }) =>
      unlocked(code, () => api(`/coach/${slug}/off`, { method: 'POST' })),
    onSuccess: () => {
      void queries.invalidateQueries({ queryKey: KEY });
      void queries.invalidateQueries({ queryKey: ['saved'] });
    },
  });
}
