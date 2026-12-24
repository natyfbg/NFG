import { useQuery } from '@tanstack/react-query';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Linking, Pressable, View } from 'react-native';

import { BodyFigure } from '@/components/BodyFigure';
import { HowTo } from '@/components/HowTo';
import { Icon } from '@/components/Icon';
import { StartWorkout } from '@/components/StartWorkout';
import { Button, Card, Page, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { drawn, pickView } from '@/lib/figure';
import { usePrefs } from '@/lib/prefs';
import { MAP, on, radius, tint, useTheme, vivid, wash } from '@/lib/theme';
import type { ExerciseDetail, ExerciseHistory } from '@/lib/types';
import { useWorkout } from '@/lib/workout';

export default function ExerciseScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const theme = useTheme();
  const { c, dark } = theme;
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
  const female = pickView(drawn(data.works.primary), drawn(data.works.secondary)).startsWith('f');
  const sides = female ? (['ff', 'fb'] as const) : (['mf', 'mb'] as const);
  const history = past.data;

  return (
    <>
      <Stack.Screen options={{ title: '' }} />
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
            <Tag key={m.key} label={m.label} fill={m.color ?? color} />
          ))}
          {data.muscles.secondary.map((m) => (
            <Tag key={m.key} label={m.label} edge={tint(m.color ?? color, dark)} />
          ))}
          {[data.equipment, data.level].filter(Boolean).map((x) => (
            <Tag key={x} label={x} />
          ))}
        </View>

        <View style={{ borderRadius: radius.lg, padding: 14, backgroundColor: wash(color, theme) }}>
          <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 20 }}>
            {sides.map((view) => (
              <BodyFigure
                key={view}
                {...data.works}
                view={view}
                whole
                color={MAP.light.main}
                help={MAP[dark ? 'dark' : 'light'].help}
                width={122}
                height={240}
              />
            ))}
          </View>
          <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 18, paddingTop: 10 }}>
            <Legend color={vivid(MAP.light.main, dark)} label="Works" />
            {data.works.secondary.length ? (
              <Legend color={MAP[dark ? 'dark' : 'light'].help} label="Helps" />
            ) : null}
          </View>
        </View>

        <T style={{ borderLeftWidth: 3, borderLeftColor: tint(color, dark), paddingLeft: 13 }}>
          {data.summary}
        </T>
        {data.videos.map((v) => (
          <Button
            key={v.key}
            title={`Watch on ${v.label}`}
            icon="youtube"
            kind="line"
            onPress={() => void Linking.openURL(v.url)}
          />
        ))}

        {data.guide?.length && data.figure ? (
          <View style={{ gap: 10 }}>
            <T kind="heading">How to do it</T>
            <HowTo cards={data.guide} figure={data.figure} color={color} />
          </View>
        ) : (
          <>
            <Steps title="Set up" items={data.setup} numbered />
            <Steps title="Do it" items={data.steps} numbered />
          </>
        )}
        {history ? (
          <Card style={{ gap: 10 }}>
            <T kind="heading">Your history</T>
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
          </Card>
        ) : null}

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
      </Page>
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

/** A fact about the exercise: filled for a muscle it works, outlined for one that helps. */
function Tag({ label, fill, edge }: { label: string; fill?: string; edge?: string }) {
  const { c } = useTheme();
  return (
    <View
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
    </View>
  );
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
      <View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: color }} />
      <T kind="label">{label}</T>
    </View>
  );
}
