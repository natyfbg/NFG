/* The coach's workouts: one day each, published from a workout he built (backend/coach.py). */
import { queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from './api';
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

export type Publish = { id: string; note: string; level: string; place: string };

/** For the admin: put a saved workout up for everyone, or what changed since. */
export function usePublish() {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: Publish) =>
      api<{ workout: CoachCard }>(`/saved/workouts/${id}/publish`, { body }),
    onSuccess: () => {
      void queries.invalidateQueries({ queryKey: KEY });
      void queries.invalidateQueries({ queryKey: ['saved'] });
    },
  });
}

export function useTakeBack() {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: (slug: string) => api(`/coach/${slug}/off`, { method: 'POST' }),
    onSuccess: () => {
      void queries.invalidateQueries({ queryKey: KEY });
      void queries.invalidateQueries({ queryKey: ['saved'] });
    },
  });
}
