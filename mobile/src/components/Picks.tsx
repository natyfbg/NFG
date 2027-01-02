import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { View } from 'react-native';

import { api } from '@/lib/api';
import { useCoach } from '@/lib/coach';
import type { Exercise } from '@/lib/types';

import { ExerciseCard, useRailWidth } from './ExerciseCard';
import { CoachPoster } from './Poster';
import { Heading, Rail } from './Rail';

/** The coach's workouts, sideways. Nothing when there are none. */
export function CoachRail({ title, text }: { title: string; text: string }) {
  const router = useRouter();
  const items = useCoach().data?.items ?? [];
  if (!items.length) return null;
  return (
    <View style={{ gap: 10 }}>
      <Heading title={title} text={text} more="See all" onMore={() => router.push('/coach')} />
      <Rail>
        {items.slice(0, 8).map((w) => (
          <CoachPoster key={w.slug} w={w} width={238} />
        ))}
      </Rail>
    </View>
  );
}

/** The exercises he builds on, as the website has them. */
function Staples({ title }: { title?: string }) {
  const width = useRailWidth();
  const { data } = useQuery({
    queryKey: ['picks'],
    staleTime: 60 * 60 * 1000,
    queryFn: () => api<{ title: string; subtitle: string; items: Exercise[] }>('/picks'),
  });
  if (!data?.items.length) return null;
  return (
    <View style={{ gap: 10 }}>
      <Heading title={title ?? data.title} text={data.subtitle} />
      <Rail>
        {data.items.map((x) => (
          <ExerciseCard key={x.slug} x={x} width={width} />
        ))}
      </Rail>
    </View>
  );
}

/** Home's Coach's Picks: his workouts once there are any, until then those exercises. */
export function Picks() {
  const { data, isPending } = useCoach();
  if (isPending) return null;
  if (!data?.items.length) return <Staples />;
  return <CoachRail title="Coach’s Picks" text="New workouts to try, one day each." />;
}

/** On Exercises, once Home shows his workouts. */
export function CoachStaples() {
  return useCoach().data?.items.length ? <Staples title="Coach’s staples" /> : null;
}
