import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import type { ProgramCard as Card } from '@/lib/types';

/** The programs, the one that suits their goal first. */
export function usePrograms() {
  const { goal, level, env } = usePrefs();
  return useQuery({
    queryKey: ['programs', goal, level, env],
    queryFn: () => api<{ items: Card[] }>('/programs', { query: { goal, level, env } }),
    placeholderData: keepPreviousData,
  });
}
