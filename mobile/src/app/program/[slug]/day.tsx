import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { Pressable, View } from 'react-native';

import { DayMark } from '@/components/DayMark';
import { ExerciseRow, Rows } from '@/components/ExerciseRow';
import { SaveWorkout } from '@/components/SaveWorkout';
import { StartWorkout } from '@/components/StartWorkout';
import { TogetherHead } from '@/components/Together';
import { Button, Page, T, Tag, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { localDay } from '@/lib/outbox';
import { useTheme } from '@/lib/theme';
import { blocks } from '@/lib/together';
import type { ProgramDay, StartFrom } from '@/lib/types';

type Params = { slug: string; week: string; day: string; level: string; env: string };

export default function ProgramDayScreen() {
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
    mutationFn: (done: boolean) =>
      api<ProgramDay>(path, { body: { level, env, done, date: localDay(new Date()) } }),
    onSuccess: (next) => {
      queries.setQueryData(key, next);
      void queries.invalidateQueries({ queryKey: ['program', slug] });
      void queries.invalidateQueries({ queryKey: ['programs'] });
      void queries.invalidateQueries({ queryKey: ['sessions'] }); // it counts as a day trained
      void queries.invalidateQueries({ queryKey: ['history', 'trained'] });
    },
  });

  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }

  const days = data.days ?? [];
  const at = days.findIndex((d) => d.key === data.day.key);
  const after = at >= 0 ? days[at + 1] : undefined;
  const from: StartFrom = { from: 'program', hub: slug, week: Number(week), day, level, env };
  return (
    <>
      <Page
        footer={
          data.open ? (
            <StartWorkout
              from={from}
              trainKey={data.train_key}
              save={!!data.items.length}
              disabled={!data.items.length}
            >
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
        color={data.day.color}
        top={
          <View style={{ gap: 10 }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
              <View style={{ flex: 1 }}>
                <T kind="label" muted>
                  {[data.program.title, `Week ${data.week}`, at >= 0 ? `Day ${at + 1}` : '']
                    .filter(Boolean)
                    .join(' · ')}
                </T>
                <T kind="title" accessibilityRole="header">
                  {data.day.name}
                </T>
              </View>
              {/* The week's days: a tap goes to that one. */}
              <View style={{ flexDirection: 'row', gap: 6 }}>
                {days.length > 1
                  ? days.map((d, i) => (
                      <Pressable
                        key={d.key}
                        accessibilityRole="button"
                        accessibilityState={{ selected: i === at }}
                        accessibilityLabel={`Day ${i + 1}, ${d.name}${d.done ? ', done' : ''}`}
                        disabled={i === at}
                        hitSlop={{ top: 6, bottom: 6, left: 3, right: 3 }}
                        onPress={() => router.setParams({ day: d.key })}
                      >
                        <DayMark
                          n={i + 1}
                          color={d.color || '#6D4C9F'}
                          on={i === at}
                          done={d.done}
                        />
                      </Pressable>
                    ))
                  : null}
              </View>
            </View>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
              {[
                data.day.focus,
                `${data.day.exercises} exercises`,
                `~${data.day.minutes} min`,
                data.day.done ? 'Done' : '',
              ].map((fact) => (fact ? <Tag key={fact} label={fact} /> : null))}
            </View>
          </View>
        }
      >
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

        {blocks(data.items).map(({ from: start, items }) => {
          const last = items[items.length - 1];
          const together = !!items[0].together;
          return (
            <View key={start}>
              {together ? (
                <TogetherHead
                  count={items.length}
                  rounds={Number(items[0].sets)}
                  rest={last.rest === '0s' ? '' : last.rest}
                />
              ) : null}
              <Rows>
                {items.map((item, k) => {
                  const i = start + k;
                  return (
                    <ExerciseRow
                      key={i}
                      n={i + 1}
                      first={!k}
                      extra={together || item.rest === '0s' ? '' : undefined}
                      color={item.exercise?.group?.color ?? data.day.color}
                      item={{
                        ...item,
                        slug: item.exercise?.slug ?? '',
                        group: item.exercise?.group ?? null,
                        works: item.exercise?.works ?? { primary: [], secondary: [] },
                        note: [item.note, item.at_home ? `At home: ${item.at_home}` : '']
                          .filter(Boolean)
                          .join(' · '),
                      }}
                    />
                  );
                })}
              </Rows>
            </View>
          );
        })}
        {after ? (
          <Button
            title={`Next: Day ${at + 2} · ${after.name}`}
            icon="arrow-right"
            kind="line"
            onPress={() => router.setParams({ day: after.key })}
          />
        ) : null}
      </Page>
    </>
  );
}
