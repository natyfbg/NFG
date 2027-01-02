import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Icon } from '@/components/Icon';
import { SaveWorkout } from '@/components/SaveWorkout';
import { Button, Card, Page, Sheet, T, Title, Waiting } from '@/components/ui';
import { workoutColor } from '@/lib/daycolor';
import { api } from '@/lib/api';
import { longDay } from '@/lib/dates';
import { summary } from '@/lib/outbox';
import { usePrefs } from '@/lib/prefs';
import { tint, useTheme } from '@/lib/theme';
import type { FinishedWorkout } from '@/lib/types';
import { useWorkout } from '@/lib/workout';

/** One finished workout: right after finishing it, or opened from History. */
export default function WorkoutScreen() {
  const { id, fresh } = useLocalSearchParams<{ id: string; fresh?: string }>();
  const { c, dark } = useTheme();
  const { units } = usePrefs();
  const router = useRouter();
  const queries = useQueryClient();
  const [asking, setAsking] = useState(false);
  // Done with no signal: it's on this phone, and the server gets it later.
  const here = id.startsWith('phone-');
  const kept = useWorkout().unsent.find((u) => u.client_id === id);
  const { data, error, refetch } = useQuery({
    queryKey: ['history', id, units],
    enabled: !here,
    initialData: () => (kept ? summary(kept.workout, kept.client_id, kept.finished_at) : undefined),
    queryFn: () => api<FinishedWorkout>(`/workouts/history/${id}`, { query: { units } }),
  });
  const remove = useMutation({
    mutationFn: () => api(`/workouts/history/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      setAsking(false);
      void queries.invalidateQueries({
        queryKey: ['history'],
        predicate: (q) => q.queryKey[1] !== id,
      });
      void queries.invalidateQueries({ queryKey: ['exercise-history'] });
      void queries.invalidateQueries({ queryKey: ['sessions'] });
      router.dismissTo({ pathname: '/mine', params: { tab: 'progress' } });
    },
  });

  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }
  const stats: [string, string][] = [
    [String(data.minutes || '<1'), data.minutes === 1 ? 'minute' : 'minutes'],
    [String(data.sets), data.sets === 1 ? 'set' : 'sets'],
    ...(data.volume ? [[data.volume, 'lifted'] as [string, string]] : []),
  ];
  return (
    <Page
      color={workoutColor(data.title, data.items)}
      top={
        <View style={{ gap: 4 }}>
          {fresh ? (
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <Icon name="check-lg" size={16} color={c.success} />
              <T kind="label" color={c.success}>
                {here
                  ? 'Saved on this phone. It joins your history when there’s signal.'
                  : 'Saved to your history'}
              </T>
            </View>
          ) : null}
          <Title action={here ? null : <SaveWorkout from={{ from: 'history', id }} />}>
            {data.title}
          </Title>
          <T muted>{longDay(data.date)}</T>
        </View>
      }
    >
      <Card style={{ flexDirection: 'row', gap: 12 }}>
        {stats.map(([value, label]) => (
          <View key={label} style={{ flex: 1 }}>
            <T kind="heading" numberOfLines={1} adjustsFontSizeToFit>
              {value}
            </T>
            <T kind="small" muted>
              {label}
            </T>
          </View>
        ))}
      </Card>

      {data.personal_bests.length ? (
        <View style={{ backgroundColor: c.goldSoft, borderRadius: 20, padding: 16, gap: 10 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
            <Icon name="trophy" size={18} color={c.goldText} />
            <T kind="heading">
              {data.personal_bests.length === 1 ? 'New personal best' : 'New personal bests'}
            </T>
          </View>
          {data.personal_bests.map((b) => (
            <View key={b.slug + b.type}>
              <T kind="strong">{b.name}</T>
              <T kind="small">{b.text}</T>
            </View>
          ))}
        </View>
      ) : null}

      <Card style={{ gap: 14 }}>
        {data.items.map((item) => (
          <View key={item.key} style={{ flexDirection: 'row', gap: 12 }}>
            <View
              style={{
                width: 4,
                borderRadius: 2,
                backgroundColor: item.group ? tint(item.group.color, dark) : c.border,
              }}
            />
            <View style={{ flex: 1, gap: 2 }}>
              <T kind="strong">{item.name}</T>
              <T kind="small" muted>
                {item.sets.map((x) => x.text).join('  ·  ')}
              </T>
            </View>
          </View>
        ))}
      </Card>
      {data.skipped.length ? (
        <T kind="small" muted>
          Skipped: {data.skipped.join(', ')}
        </T>
      ) : null}

      {fresh ? (
        <Button title="Done" onPress={() => router.dismissTo('/')} />
      ) : here ? null : (
        <Button title="Delete this workout" kind="danger" onPress={() => setAsking(true)} />
      )}
      <Sheet open={asking} onClose={() => setAsking(false)} title="Delete this workout?">
        <T muted>Its sets stop counting toward your history and personal bests.</T>
        {remove.error ? (
          <T kind="small" color={c.danger}>
            {remove.error.message}
          </T>
        ) : null}
        <Button
          title="Delete"
          kind="danger"
          busy={remove.isPending}
          onPress={() => remove.mutate()}
        />
        <Button title="Keep it" kind="line" onPress={() => setAsking(false)} />
      </Sheet>
    </Page>
  );
}
