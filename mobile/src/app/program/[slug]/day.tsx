import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { Pressable, View, ViewStyle } from 'react-native';

import { Thumb } from '@/components/BodyFigure';
import { SaveWorkout } from '@/components/SaveWorkout';
import { StartWorkout } from '@/components/StartWorkout';
import { Button, Page, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { Colors, radius, useStyles, useTheme } from '@/lib/theme';
import type { ProgramDay, StartFrom } from '@/lib/types';

type Params = { slug: string; week: string; day: string; level: string; env: string };

export default function ProgramDayScreen() {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const queries = useQueryClient();
  const { slug, week, day, level, env } = useLocalSearchParams<Params>();
  const path = `/programs/${slug}/weeks/${week}/days/${day}`;
  const key = ['program', slug, 'day', week, day, level, env];
  const { data, error, refetch } = useQuery({
    queryKey: key,
    queryFn: () => api<ProgramDay>(path, { query: { level, env } }),
  });
  const mark = useMutation({
    mutationFn: (done: boolean) => api<ProgramDay>(path, { body: { level, env, done } }),
    onSuccess: (next) => {
      queries.setQueryData(key, next);
      void queries.invalidateQueries({ queryKey: ['program', slug] });
      void queries.invalidateQueries({ queryKey: ['programs'] });
    },
  });

  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }

  const from: StartFrom = { from: 'program', hub: slug, week: Number(week), day, level, env };
  return (
    <>
      <Stack.Screen
        options={{
          title: data.program.title,
          headerRight: () => (data.items.length ? <SaveWorkout from={from} /> : null),
        }}
      />
      <Page
        footer={
          data.open ? (
            <StartWorkout from={from} trainKey={data.train_key} disabled={!data.items.length}>
              <Button
                title={data.day.done ? 'Not done after all' : 'Mark as done'}
                icon={data.day.done ? undefined : 'check-lg'}
                kind="quiet"
                small
                busy={mark.isPending}
                onPress={() => mark.mutate(!data.day.done)}
              />
            </StartWorkout>
          ) : undefined
        }
      >
        <View style={{ gap: 4 }}>
          <T kind="label" muted>
            Week {data.week}
          </T>
          <T kind="title" accessibilityRole="header">
            {data.day.name}
          </T>
          <T muted>
            {[data.day.focus, `${data.day.exercises} exercises`, `${data.day.minutes} min`]
              .filter(Boolean)
              .join(' · ')}
          </T>
          {data.day.done ? (
            <T kind="label" color={c.success}>
              Done
            </T>
          ) : null}
        </View>
        {data.week_notes ? (
          <T kind="small" muted>
            {data.week_notes}
          </T>
        ) : null}
        {data.open ? null : (
          <T kind="small" muted>
            This week opens when the weeks before it are done.
          </T>
        )}
        {mark.error ? (
          <T kind="small" color={c.danger}>
            {mark.error.message}
          </T>
        ) : null}

        <View style={{ gap: 8 }}>
          {data.items.map((item, i) => (
            <Pressable
              key={i}
              accessibilityRole="button"
              disabled={!item.exercise}
              onPress={() =>
                item.exercise &&
                router.push({
                  pathname: '/exercise/[slug]',
                  params: { slug: item.exercise.slug },
                })
              }
              style={({ pressed }) => [s.row, pressed && { opacity: 0.7 }]}
            >
              {item.exercise ? (
                <Thumb
                  works={item.exercise.works}
                  color={item.exercise.group?.color ?? data.day.color}
                />
              ) : null}
              <View style={{ flex: 1, gap: 2 }}>
                <T kind="strong" numberOfLines={2}>
                  {item.name}
                </T>
                <T kind="small" muted>
                  {[`${item.sets} × ${item.reps}`, item.rest ? `rest ${item.rest}` : '']
                    .filter(Boolean)
                    .join(' · ')}
                </T>
                {item.note || item.at_home ? (
                  <T kind="small" muted numberOfLines={3}>
                    {[item.note, item.at_home ? `At home: ${item.at_home}` : '']
                      .filter(Boolean)
                      .join(' · ')}
                  </T>
                ) : null}
              </View>
            </Pressable>
          ))}
        </View>
      </Page>
    </>
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 10,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
});
