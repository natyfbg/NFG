import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, View, ViewStyle } from 'react-native';

import { DayMark } from '@/components/DayMark';
import { Heart } from '@/components/Heart';
import { Icon } from '@/components/Icon';
import { ProgressBar } from '@/components/ProgressBar';
import { Heading, Rail } from '@/components/Rail';
import { ShareAnd } from '@/components/ShareButton';
import { SourcesLink } from '@/components/SourcesLink';
import { Button, Card, Page, Segmented, Sheet, T, Tag, Title, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import { Colors, on, radius, tint, useStyles, useTheme, wash } from '@/lib/theme';
import type { DayCard, Option, Program } from '@/lib/types';

export default function ProgramScreen() {
  const s = useStyles(make);
  const theme = useTheme();
  const { c } = theme;
  const router = useRouter();
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const { level, env } = usePrefs();
  const [setup, setSetup] = useState<{ level?: string; env?: string }>({});
  const [picked, setPicked] = useState<number | null>(null);
  const [how, setHow] = useState(false);
  const [asking, setAsking] = useState(false);
  const queries = useQueryClient();
  const { data, error, refetch, isPlaceholderData } = useQuery({
    queryKey: ['program', slug, setup, level, env],
    queryFn: () =>
      api<Program>(`/programs/${slug}`, {
        query: { ...setup, prefer_level: level, prefer_env: env },
      }),
    placeholderData: keepPreviousData,
  });

  const reset = useMutation({
    mutationFn: () =>
      api(`/programs/${slug}/reset`, { body: { level: data?.level, env: data?.env } }),
    onSuccess: async () => {
      await Promise.all(
        ['program', 'programs', 'sessions'].map((k) =>
          queries.invalidateQueries({ queryKey: [k] }),
        ),
      );
      setPicked(null);
      setAsking(false);
    },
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
  const { next, progress } = data;
  const shown = data.weeks.find((w) => w.number === (picked ?? next?.week ?? 1)) ?? data.weeks[0];
  const nextWeek = data.weeks.find((w) => w.number === next?.week);
  const nextDay = (nextWeek?.days.findIndex((d) => d.key === next?.key) ?? 0) + 1;
  const facts = [
    `${data.weeks.length} weeks`,
    data.weeks[0]?.days.length ? `${data.weeks[0].days.length} days a week` : '',
    data.session_minutes ? `~${data.session_minutes} min` : '',
    [{ home: 'Home', gym: 'Gym' }[data.where ?? ''], data.kit?.toLowerCase()]
      .filter(Boolean)
      .join(': '),
    data.goal,
  ].filter(Boolean);
  // An older server only says what this setup is, not what the plan is.
  const [about, summary] = data.about ? [data.about, data.summary] : [data.summary, ''];

  return (
    <>
      <Page
        top={
          <View style={{ gap: 8 }}>
            <Title
              action={
                data.own ? (
                  <Button
                    title="Edit"
                    icon="pencil"
                    kind="line"
                    small
                    onPress={() =>
                      router.push({ pathname: '/program/build', params: { of: data.slug } })
                    }
                  />
                ) : (
                  <ShareAnd path={`/programs/${data.slug}`}>
                    <Heart program={data.slug} />
                  </ShareAnd>
                )
              }
            >
              {data.title}
            </Title>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
              {facts.map((fact) => (
                <Tag key={fact} label={fact} />
              ))}
            </View>
            {about ? <T muted>{about}</T> : null}
          </View>
        }
      >
        {data.levels.length > 1 || data.envs.length > 1 ? (
          <Card style={{ gap: 8, padding: 12 }}>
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
            {summary && summary !== about ? (
              <T kind="small" muted style={{ paddingHorizontal: 4 }}>
                {summary}
              </T>
            ) : null}
          </Card>
        ) : null}

        {next ? (
          <Card style={{ gap: 10, paddingLeft: 20, overflow: 'hidden' }}>
            <View style={[s.edge, { backgroundColor: next.color || c.gold }]} />
            <View style={{ flexDirection: 'row', gap: 8 }}>
              <T kind="label" color={c.goldText} style={{ flex: 1 }}>
                {progress.started ? 'Next up' : 'Start here'}
              </T>
              <T kind="label" muted>
                {[`Week ${next.week} of ${data.weeks.length}`, nextWeek?.title]
                  .filter(Boolean)
                  .join(' · ')}
              </T>
            </View>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
              <View style={[s.pill, { backgroundColor: next.color || c.ink }]}>
                <T kind="label" color={next.color ? on(next.color) : c.onInk}>
                  Day {nextDay}
                </T>
              </View>
              <T kind="big" style={{ flex: 1 }}>
                {next.name}
              </T>
            </View>
            <T kind="small" muted>
              {[next.focus, `${next.exercises} exercises`, `~${next.minutes} min`]
                .filter(Boolean)
                .join(' · ')}
            </T>
            {next.names?.length ? (
              <View
                style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}
              >
                {next.names.map((name) => (
                  <Tag inCard key={name} label={name} />
                ))}
                {next.exercises > next.names.length ? (
                  <T kind="label" muted>
                    +{next.exercises - next.names.length} more
                  </T>
                ) : null}
              </View>
            ) : null}
            <Button
              title={progress.started ? 'Open this day' : `Start week ${next.week}`}
              onPress={() => openDay(next.week, next)}
            />
          </Card>
        ) : null}

        {progress.started ? (
          <View style={{ gap: 6 }}>
            <ProgressBar percent={progress.percent} />
            <T kind="small" muted>
              {progress.done_days} of {progress.total_days} days done
              {progress.finished ? '. You finished the program.' : ''}
            </T>
          </View>
        ) : null}

        <View style={{ gap: 10 }}>
          <Heading title="Weeks" />
          <Rail>
            {data.weeks.map((w) => {
              const lit = w.number === shown?.number;
              return (
                <Pressable
                  key={w.number}
                  accessibilityRole="button"
                  accessibilityState={{ selected: lit }}
                  accessibilityLabel={`Week ${w.number}${w.open ? '' : ', opens after the week before'}`}
                  onPress={() => setPicked(w.number)}
                  style={({ pressed }) => [
                    s.tile,
                    lit && { borderColor: c.gold, borderWidth: 2 },
                    pressed && { opacity: 0.7 },
                  ]}
                >
                  <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
                    <T kind="heading" muted={!w.open}>
                      {w.number}
                    </T>
                    {w.complete ? (
                      <Icon name="check-lg" size={14} color={c.success} />
                    ) : w.open ? null : (
                      <Icon name="lock" size={11} color={c.muted} />
                    )}
                  </View>
                  <T kind="note" muted numberOfLines={1}>
                    {w.title}
                  </T>
                  <View style={{ flexDirection: 'row', gap: 4 }}>
                    {w.days.map((d) => (
                      <View key={d.key} style={[s.bit, d.done && { backgroundColor: c.success }]} />
                    ))}
                  </View>
                </Pressable>
              );
            })}
          </Rail>
        </View>

        {shown ? (
          <View style={{ gap: 10, opacity: isPlaceholderData ? 0.5 : 1 }}>
            <Heading
              title={[`Week ${shown.number}`, shown.title].filter(Boolean).join(' · ')}
              text={
                shown.open
                  ? shown.notes
                  : 'Opens when the weeks before it are done. You can look ahead.'
              }
            />
            {shown.days.map((d, i) => {
              const color = d.color || '#6D4C9F';
              const isNext = next?.week === shown.number && next.key === d.key;
              return (
                <Pressable
                  key={d.key}
                  accessibilityRole="button"
                  onPress={() => openDay(shown.number, d)}
                  style={({ pressed }) => [
                    s.day,
                    isNext && { borderColor: tint(color, theme.dark) },
                    pressed && { opacity: 0.7 },
                  ]}
                >
                  <View style={[s.edge, { backgroundColor: color }]} />
                  <DayMark n={i + 1} color={color} on={isNext} done={d.done} />
                  <View style={{ flex: 1, gap: 1 }}>
                    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
                      <T kind="strong" style={{ flexShrink: 1 }}>
                        {d.name}
                      </T>
                      {isNext ? (
                        <View style={[s.next, { backgroundColor: wash(color, theme) }]}>
                          <T kind="note">Next</T>
                        </View>
                      ) : null}
                    </View>
                    <T kind="note" muted numberOfLines={2}>
                      {[d.focus, `${d.exercises} exercises`, `~${d.minutes} min`]
                        .filter(Boolean)
                        .join(' · ')}
                    </T>
                  </View>
                  <Icon name="chevron-right" size={13} color={c.muted} />
                </Pressable>
              );
            })}
          </View>
        ) : null}

        {data.phases?.length || data.rules?.length ? (
          <Card style={{ paddingVertical: 2 }}>
            <Pressable
              accessibilityRole="button"
              accessibilityState={{ expanded: how }}
              onPress={() => setHow(!how)}
              style={s.week}
            >
              <T kind="strong" style={{ flex: 1 }}>
                How this plan works
              </T>
              <Icon name={how ? 'dash-lg' : 'plus-lg'} size={14} color={c.muted} />
            </Pressable>
            {how ? (
              <View style={{ gap: 14, paddingBottom: 14 }}>
                {data.phases?.map((p) => (
                  <View key={p.name} style={{ gap: 2 }}>
                    <T kind="label" color={c.goldText}>
                      {p.weeks[0] === p.weeks[1]
                        ? `Week ${p.weeks[0]}`
                        : `Weeks ${p.weeks[0]}–${p.weeks[1]}`}
                    </T>
                    <T kind="strong">{p.name}</T>
                    {p.main ? (
                      <T kind="small">
                        Main lifts {p.main}
                        {p.others ? ` · others ${p.others}` : ''}
                        {p.extra?.map(([name, dose]) => ` · ${name} ${dose}`).join('')}
                      </T>
                    ) : null}
                    {p.note ? (
                      <T kind="small" muted>
                        {p.note}
                      </T>
                    ) : null}
                  </View>
                ))}
                {data.rules?.map((r) => (
                  <View key={r} style={{ flexDirection: 'row', gap: 10 }}>
                    <View style={s.dot} />
                    <T kind="small" style={{ flex: 1 }}>
                      {r}
                    </T>
                  </View>
                ))}
                <SourcesLink title="The research behind it" />
              </View>
            ) : null}
          </Card>
        ) : null}
        {data.progress.started ? (
          <Button title="Start over" kind="quiet" onPress={() => setAsking(true)} />
        ) : null}
      </Page>
      <Sheet open={asking} onClose={() => setAsking(false)} title="Start this plan over?">
        <T muted>
          The days you ticked in this setup are cleared, so you’re back at week 1. Your finished
          workouts and personal bests stay.
        </T>
        {reset.error ? (
          <T kind="small" color={c.danger}>
            {reset.error.message}
          </T>
        ) : null}
        <Button
          title="Start over"
          kind="danger"
          busy={reset.isPending}
          onPress={() => reset.mutate()}
        />
        <Button title="Keep my progress" kind="line" onPress={() => setAsking(false)} />
      </Sheet>
    </>
  );
}

const make = (c: Colors) => ({
  dot: { width: 6, height: 6, borderRadius: 3, marginTop: 7, backgroundColor: c.gold } as ViewStyle,
  edge: { position: 'absolute', left: 0, top: 0, bottom: 0, width: 5 } as ViewStyle,
  pill: { paddingHorizontal: 11, paddingVertical: 4, borderRadius: radius.pill } as ViewStyle,
  next: { paddingHorizontal: 8, paddingVertical: 1, borderRadius: radius.pill } as ViewStyle,
  tile: {
    width: 88,
    minHeight: 78,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 4,
    paddingHorizontal: 6,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  bit: { width: 7, height: 7, borderRadius: 4, backgroundColor: c.borderStrong } as ViewStyle,
  week: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 56 } as ViewStyle,
  day: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 66,
    paddingLeft: 17,
    paddingRight: 14,
    paddingVertical: 10,
    borderRadius: radius.md,
    borderWidth: 1.5,
    borderColor: c.border,
    backgroundColor: c.surface,
    overflow: 'hidden',
  } as ViewStyle,
});
