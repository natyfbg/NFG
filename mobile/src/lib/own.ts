/* Building your own program. The server makes the week of a draft (draft.ts), so the website and
   the app plan the same; nothing is kept until it's saved. */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from './api';
import type { Draft } from './draft';
import type { OwnView } from './types';

export const useOwnWeek = (draft: Draft) =>
  useQuery({
    queryKey: ['own', draft],
    queryFn: () => api<OwnView>('/own/check', { body: draft }),
    placeholderData: keepPreviousData,
    gcTime: 30 * 60 * 1000, // every tap is a new one: not worth a week on the phone
  });

type Made = { slug: string; first: { day: string; level: string; env: string } };

export function useSaveOwn() {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: (draft: Draft) => api<Made>('/own', { body: draft }),
    onSuccess: ({ slug }) => again(queries, slug),
  });
}

export function useDeleteOwn() {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: (slug: string) => api(`/own/${slug}`, { method: 'DELETE' }),
    onSuccess: () => again(queries),
  });
}

/** Everything that shows a program or what's next asks again; nothing waits for it. The builder
    itself only the next time it's opened. */
function again(queries: ReturnType<typeof useQueryClient>, slug?: string) {
  const stale = [['programs'], ['sessions'], ...(slug ? [['program', slug]] : [])];
  for (const queryKey of stale) void queries.invalidateQueries({ queryKey });
  void queries.invalidateQueries({ queryKey: ['own'], refetchType: 'none' });
}
