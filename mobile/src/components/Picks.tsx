import { useQuery } from '@tanstack/react-query';
import { View } from 'react-native';

import { api } from '@/lib/api';
import type { Exercise } from '@/lib/types';

import { ExerciseCard, useRailWidth } from './ExerciseCard';
import { Heading, Rail } from './Rail';

/** The Coach's Picks, sideways, like on the website's Home. Nothing when there are none. */
export function Picks() {
  const width = useRailWidth();
  const { data } = useQuery({
    queryKey: ['picks'],
    staleTime: 60 * 60 * 1000,
    queryFn: () => api<{ title: string; subtitle: string; items: Exercise[] }>('/picks'),
  });
  if (!data?.items.length) return null;
  return (
    <View style={{ gap: 10 }}>
      <Heading title={data.title} text={data.subtitle} />
      <Rail>
        {data.items.map((x) => (
          <ExerciseCard key={x.slug} x={x} width={width} />
        ))}
      </Rail>
    </View>
  );
}
