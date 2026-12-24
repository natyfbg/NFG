import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, View, ViewStyle } from 'react-native';

import { Heart } from '@/components/Heart';
import { Icon } from '@/components/Icon';
import { ProgressBar } from '@/components/ProgressBar';
import { Button, Card, Page, Segmented, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import { Colors, tint, useStyles, useTheme } from '@/lib/theme';
import type { DayCard, Option, Program } from '@/lib/types';

export default function ProgramScreen() {
  const s = useStyles(make);
  const { c, dark } = useTheme();
  const router = useRouter();
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const { level, env } = usePrefs();
  const [setup, setSetup] = useState<{ level?: string; env?: string }>({});
  const [picked, setPicked] = useState<number | null>(null);
  const { data, error, refetch, isPlaceholderData } = useQuery({
    queryKey: ['program', slug, setup, level, env],
    queryFn: () =>
      api<Program>(`/programs/${slug}`, {
        query: { ...setup, prefer_level: level, prefer_env: env },
      }),
    placeholderData: keepPreviousData,
  });

  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }

  const openDay = (week: number, day: DayCard) =>
    router.push({
      pathname: '/program/[slug]/day',
      params: { slug, week: String(week), day: day.key, level: data.level, env: data.env },
    });
  const pairs = (list: Option[]) => list.map((o): [string, string] => [o.key, o.label]);
  const shown = picked ?? data.next?.week ?? 1;

  return (
    <>
      <Stack.Screen options={{ title: '', headerRight: () => <Heart program={data.slug} /> }} />
      <Page>
        <View style={{ gap: 6 }}>
          <T kind="title" accessibilityRole="header">
            {data.title}
          </T>
          {data.summary ? <T muted>{data.summary}</T> : null}
        </View>

        <View style={{ gap: 8 }}>
          {data.levels.length > 1 ? (
            <Segmented
              label="Your level"
              options={pairs(data.levels)}
              value={data.level}
              onChange={(v) => setSetup({ level: v, env: data.env })}
            />
          ) : null}
          {data.envs.length > 1 ? (
            <Segmented
              label="Where you train"
              options={pairs(data.envs)}
              value={data.env}
              onChange={(v) => setSetup({ level: data.level, env: v })}
            />
          ) : null}
        </View>

        {data.next ? (
          <Card style={{ gap: 12 }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
              <View style={[s.mark, { backgroundColor: tint(data.next.color || c.muted, dark) }]} />
              <View style={{ flex: 1 }}>
                <T kind="label" muted>
                  {data.progress.started ? 'Next up' : 'Start here'} · Week {data.next.week}
                </T>
                <T kind="heading">{data.next.name}</T>
                <T kind="small" muted>
                  {data.next.exercises} exercises · {data.next.minutes} min
                </T>
              </View>
            </View>
            <Button
              title="Open this day"
              onPress={() => data.next && openDay(data.next.week, data.next)}
            />
          </Card>
        ) : null}

        {data.progress.started ? (
          <View style={{ gap: 6 }}>
            <ProgressBar percent={data.progress.percent} />
            <T kind="small" muted>
              {data.progress.done_days} of {data.progress.total_days} days done
              {data.progress.finished ? '. You finished the program.' : ''}
            </T>
          </View>
        ) : null}

        <View style={{ gap: 8, opacity: isPlaceholderData ? 0.5 : 1 }}>
          <T kind="heading">Weeks</T>
          {data.weeks.map((w) => {
            const on = w.number === shown;
            const done = w.days.filter((d) => d.done).length;
            return (
              <Card key={w.number} style={{ paddingVertical: 2 }}>
                <Pressable
                  accessibilityRole="button"
                  accessibilityState={{ expanded: on }}
                  accessibilityLabel={`Week ${w.number}${w.open ? '' : ', opens after the week before'}`}
                  onPress={() => setPicked(on ? 0 : w.number)}
                  style={s.week}
                >
                  <View style={{ flex: 1 }}>
                    <T kind="strong">Week {w.number}</T>
                    {w.title ? (
                      <T kind="small" muted numberOfLines={1}>
                        {w.title}
                      </T>
                    ) : null}
                  </View>
                  {w.complete ? (
                    <Icon name="check-lg" size={17} color={c.success} />
                  ) : !w.open ? (
                    <Icon name="lock" size={14} color={c.muted} />
                  ) : (
                    <T kind="label" muted>
                      {done}/{w.days.length}
                    </T>
                  )}
                </Pressable>
                {on ? (
                  <>
                    {w.notes ? (
                      <T kind="small" muted style={{ paddingBottom: 10 }}>
                        {w.notes}
                      </T>
                    ) : null}
                    {w.open ? null : (
                      <T kind="small" muted style={{ paddingBottom: 10 }}>
                        Opens when the weeks before it are done. You can look ahead.
                      </T>
                    )}
                    {w.days.map((d) => (
                      <Pressable
                        key={d.key}
                        accessibilityRole="button"
                        onPress={() => openDay(w.number, d)}
                        style={({ pressed }) => [s.day, pressed && { opacity: 0.6 }]}
                      >
                        <View
                          style={[s.mark, { height: 28, backgroundColor: tint(d.color, dark) }]}
                        />
                        <View style={{ flex: 1 }}>
                          <T kind="strong">{d.name}</T>
                          <T kind="small" muted numberOfLines={1}>
                            {d.focus || `${d.exercises} exercises`} · {d.minutes} min
                          </T>
                        </View>
                        <Icon
                          name={d.done ? 'check-lg' : 'chevron-right'}
                          size={d.done ? 17 : 13}
                          color={d.done ? c.success : c.muted}
                        />
                      </Pressable>
                    ))}
                  </>
                ) : null}
              </Card>
            );
          })}
        </View>
      </Page>
    </>
  );
}

const make = (c: Colors) => ({
  mark: { width: 5, height: 44, borderRadius: 3 } as ViewStyle,
  week: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 56 } as ViewStyle,
  day: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 60,
    borderTopWidth: 1,
    borderTopColor: c.border,
  } as ViewStyle,
});
