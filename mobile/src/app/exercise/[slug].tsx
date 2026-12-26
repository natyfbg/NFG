import { useQuery } from '@tanstack/react-query';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Linking, Pressable, View } from 'react-native';

import { GROUPS } from '@/art/mixer';
import { AddToWorkout } from '@/components/AddToWorkout';
import { LineChart } from '@/components/Chart';
import { ExerciseCard } from '@/components/ExerciseCard';
import { ExerciseViewer } from '@/components/ExerciseViewer';
import { Heart } from '@/components/Heart';
import { HowTo } from '@/components/HowTo';
import { Icon } from '@/components/Icon';
import { Heading, Rail } from '@/components/Rail';
import { StartWorkout } from '@/components/StartWorkout';
import { Button, Card, Page, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import { on, radius, tint, useTheme } from '@/lib/theme';
import type { ExerciseDetail, ExerciseHistory } from '@/lib/types';
import { useWorkout } from '@/lib/workout';

export default function ExerciseScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const { c, dark } = useTheme();
  const [more, setMore] = useState(false);
  const { workout } = useWorkout();
  // Opened from a workout ("How to"), a button to start another would be in the way.
  const mine = workout?.source.key === `exercise:${slug}`;
  const { units } = usePrefs();
  const router = useRouter();
  const { data, error, refetch } = useQuery({
    queryKey: ['exercise', slug],
    queryFn: () => api<ExerciseDetail>(`/exercises/${slug}`),
  });
  const past = useQuery({
    queryKey: ['exercise-history', slug, units],
    queryFn: async () =>
      (await api<{ history: ExerciseHistory }>(`/exercises/${slug}/history`, { query: { units } }))
        .history,
  });

  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }

  const color = data.group?.color ?? c.muted;
  const history = past.data;

  return (
    <>
      <Stack.Screen options={{ title: '', headerRight: () => <Heart exercise={data} /> }} />
      <Page
        footer={
          workout && !mine ? undefined : (
            <StartWorkout
              from={{ from: 'exercise', slug }}
              trainKey={`exercise:${slug}`}
              title="Log your sets"
              ahead={false}
            />
          )
        }
      >
        <T kind="title" accessibilityRole="header">
          {data.name}
        </T>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: -4 }}>
          {data.muscles.primary.map((m) => (
            <Tag key={m.key} label={m.label} fill={m.color ?? color} muscle={m.key} />
          ))}
          {data.muscles.secondary.map((m) => (
            <Tag key={m.key} label={m.label} edge={tint(m.color ?? color, dark)} muscle={m.key} />
          ))}
          {[data.equipment, data.level].filter(Boolean).map((x) => (
            <Tag key={x} label={x} />
          ))}
        </View>

        <AddToWorkout slug={data.slug} name={data.name} />
        {history ? (
          <View style={{ flexDirection: 'row', gap: 8 }}>
            <View style={{ paddingTop: 2 }}>
              <Icon name="clock-history" size={15} color={c.muted} />
            </View>
            <T kind="small" muted style={{ flex: 1 }}>
              Last time ({history.last_date}): <T kind="label">{history.last_text}</T>
              {history.recent.length > 1 ? (
                <>
                  {' '}
                  · best <T kind="label">{history.best_text}</T>
                </>
              ) : null}
            </T>
          </View>
        ) : null}

        <ExerciseViewer data={data} color={color} />

        {data.videos.map((v) => (
          <Button
            key={v.key}
            title={`Watch on ${v.label}`}
            icon="youtube"
            kind="line"
            onPress={() => void Linking.openURL(v.url)}
          />
        ))}
        <T style={{ borderLeftWidth: 3, borderLeftColor: tint(color, dark), paddingLeft: 13 }}>
          {data.summary}
        </T>

        {history ? (
          <Card style={{ gap: 10 }}>
            <Heading title="Your history" />
            <View style={{ flexDirection: 'row', gap: 16 }}>
              <View style={{ flex: 1 }}>
                <T kind="label" muted>
                  Best
                </T>
                <T kind="strong">{history.best_text}</T>
                <T kind="small" muted>
                  {history.best_date}
                </T>
              </View>
              <View style={{ flex: 1 }}>
                <T kind="label" muted>
                  Last time
                </T>
                <T kind="strong">{history.last_text}</T>
                <T kind="small" muted>
                  {history.last_date}
                </T>
              </View>
            </View>
            <Past history={history} />
          </Card>
        ) : null}

        {data.guide?.length ? (
          <View style={{ gap: 10 }}>
            <T kind="heading">How to do it</T>
            <HowTo cards={data.guide} color={color} />
          </View>
        ) : (
          <>
            <Steps title="Set up" items={data.setup} numbered />
            <Steps title="Do it" items={data.steps} numbered />
          </>
        )}

        <Pressable
          accessibilityRole="button"
          accessibilityState={{ expanded: more }}
          onPress={() => setMore(!more)}
        >
          <Card
            style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 14 }}
          >
            <T kind="strong" style={{ flex: 1 }}>
              Tips, mistakes and safety
            </T>
            <Icon name={more ? 'dash-lg' : 'plus-lg'} size={14} color={c.muted} />
          </Card>
        </Pressable>
        {more ? (
          <>
            {data.breathing ? <Steps title="Breathing" items={[data.breathing]} /> : null}
            <Steps title="Keep in mind" items={data.cues} />
            <Steps title="Common mistakes" items={data.mistakes} />
            <Steps title="Stay safe" items={data.safety} />
          </>
        ) : null}

        {data.variations.length ? (
          <View style={{ gap: 8 }}>
            {data.variations.map((v) => (
              <Pressable
                key={v.kind + v.slug}
                accessibilityRole="button"
                onPress={() =>
                  router.push({ pathname: '/exercise/[slug]', params: { slug: v.slug } })
                }
              >
                <Card
                  style={{
                    flexDirection: 'row',
                    alignItems: 'center',
                    gap: 10,
                    paddingVertical: 13,
                  }}
                >
                  <View
                    style={{
                      paddingHorizontal: 9,
                      paddingVertical: 3,
                      borderRadius: radius.pill,
                      backgroundColor: v.kind === 'easier' ? c.successSoft : c.goldSoft,
                    }}
                  >
                    <T kind="label" color={v.kind === 'easier' ? c.success : c.goldText}>
                      {v.kind === 'easier' ? 'Easier' : 'Harder'}
                    </T>
                  </View>
                  <T kind="strong" style={{ flex: 1 }}>
                    {v.name}
                  </T>
                  <Icon name="chevron-right" size={13} color={c.muted} />
                </Card>
              </Pressable>
            ))}
          </View>
        ) : null}
        {data.like?.length ? (
          <View style={{ gap: 10 }}>
            <Heading title="More like this" />
            <Rail>
              {data.like.map((x) => (
                <ExerciseCard key={x.slug} x={x} width={118} brief />
              ))}
            </Rail>
          </View>
        ) : null}
      </Page>
    </>
  );
}

/** How it went over the last workouts, and those workouts. */
function Past({ history }: { history: NonNullable<ExerciseHistory> }) {
  const { c } = useTheme();
  const router = useRouter();
  const [all, setAll] = useState(false);
  const { values, labels } = history.chart;
  const amount = (v: number) => `${Number(v.toFixed(1))} ${history.unit}`;
  const rows = all ? history.recent : history.recent.slice(0, 3);
  return (
    <>
      {values.length > 1 ? (
        <View style={{ gap: 4, marginTop: 6 }}>
          <T kind="strong">{history.metric}</T>
          <LineChart
            values={values}
            ends={[labels[0], labels[labels.length - 1]]}
            height={150}
            label={`${history.metric} in the last ${values.length} workouts, from ${amount(values[0])} to ${amount(values[values.length - 1])}.`}
            readout={(i) => `${labels[i]}: ${amount(values[i])}`}
          />
        </View>
      ) : null}
      {history.e1rm ? (
        <T kind="small" muted>
          Estimated one-rep max: {history.e1rm}
        </T>
      ) : null}
      <View style={{ marginBottom: -8 }}>
        {rows.map((r) => (
          <Pressable
            key={r.session_id}
            accessibilityRole="button"
            onPress={() => router.push({ pathname: '/workout/[id]', params: { id: r.session_id } })}
            style={({ pressed }) => ({
              flexDirection: 'row',
              alignItems: 'center',
              gap: 10,
              minHeight: 52,
              paddingVertical: 6,
              borderTopWidth: 1,
              borderTopColor: c.border,
              opacity: pressed ? 0.6 : 1,
            })}
          >
            <View style={{ flex: 1 }}>
              <T kind="label" muted>
                {r.date}
              </T>
              <T kind="small">{r.sets}</T>
            </View>
            <Icon name="chevron-right" size={12} color={c.muted} />
          </Pressable>
        ))}
        {history.recent.length > 3 && !all ? (
          <Button
            title={`Show ${history.recent.length} workouts`}
            kind="quiet"
            small
            onPress={() => setAll(true)}
          />
        ) : null}
      </View>
    </>
  );
}

function Steps({ title, items, numbered }: { title: string; items: string[]; numbered?: boolean }) {
  const { c } = useTheme();
  if (!items.length) return null;
  return (
    <View style={{ gap: 8 }}>
      <T kind="heading">{title}</T>
      {items.map((text, i) => (
        <View key={i} style={{ flexDirection: 'row', gap: 12 }}>
          {numbered ? (
            <T kind="strong" color={c.goldText} style={{ width: 18, lineHeight: 24 }}>
              {i + 1}
            </T>
          ) : null}
          <T style={{ flex: 1 }}>{text}</T>
        </View>
      ))}
    </View>
  );
}

/** A fact about the exercise: filled for a muscle it works, outlined for one that helps. A
    muscle goes to the exercises for it. */
function Tag(props: { label: string; fill?: string; edge?: string; muscle?: string }) {
  const { label, fill, edge, muscle } = props;
  const { c } = useTheme();
  const router = useRouter();
  const group = muscle && GROUPS.find((g) => g.onBody && g.muscles.includes(muscle));
  return (
    <Pressable
      accessibilityRole={group ? 'link' : undefined}
      disabled={!group}
      hitSlop={{ top: 5, bottom: 5 }}
      onPress={() => group && router.push({ pathname: '/browse', params: { groups: group.key } })}
      style={{
        paddingHorizontal: 12,
        paddingVertical: 5,
        borderRadius: radius.pill,
        borderWidth: 1,
        borderColor: fill ?? edge ?? c.border,
        backgroundColor: fill ?? c.surface,
      }}
    >
      <T kind="label" color={fill ? on(fill) : c.text}>
        {label}
      </T>
    </Pressable>
  );
}
