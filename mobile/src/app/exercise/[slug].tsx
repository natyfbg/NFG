import { useQuery } from '@tanstack/react-query';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { Linking, Pressable, View } from 'react-native';

import { BodyFigure } from '@/components/BodyFigure';
import { Icon } from '@/components/Icon';
import { Button, Card, Page, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { drawn, pickView } from '@/lib/figure';
import { usePrefs } from '@/lib/prefs';
import { tint, useTheme } from '@/lib/theme';
import type { ExerciseDetail, ExerciseHistory } from '@/lib/types';

export default function ExerciseScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const { c, dark } = useTheme();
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
  const names = (list: { label: string }[]) => list.map((m) => m.label).join(', ');
  const history = past.data;

  return (
    <>
      <Stack.Screen options={{ title: '' }} />
      <Page>
        <View style={{ gap: 4 }}>
          <T kind="title" accessibilityRole="header">
            {data.name}
          </T>
          <T muted>{[data.level, data.equipment].filter(Boolean).join(' · ')}</T>
        </View>

        <Card style={{ flexDirection: 'row', alignItems: 'center', gap: 16 }}>
          <View style={{ flexDirection: 'row', gap: 4 }}>
            {sides.map((view) => (
              <BodyFigure
                key={view}
                {...data.works}
                view={view}
                whole
                color={color}
                width={78}
                height={162}
              />
            ))}
          </View>
          <View style={{ flex: 1, gap: 12 }}>
            {data.muscles.primary.length ? (
              <View>
                <T kind="label" color={tint(color, dark)}>
                  Works
                </T>
                <T kind="strong">{names(data.muscles.primary)}</T>
              </View>
            ) : null}
            {data.muscles.secondary.length ? (
              <View>
                <T kind="label" muted>
                  Helps
                </T>
                <T kind="small">{names(data.muscles.secondary)}</T>
              </View>
            ) : null}
          </View>
        </Card>

        <T>{data.summary}</T>
        {data.videos.map((v) => (
          <Button
            key={v.key}
            title={`Watch on ${v.label}`}
            icon="youtube"
            kind="line"
            onPress={() => void Linking.openURL(v.url)}
          />
        ))}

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

        <Steps title="Set up" items={data.setup} numbered />
        <Steps title="Do it" items={data.steps} numbered />
        {data.breathing ? <Steps title="Breathing" items={[data.breathing]} /> : null}
        <Steps title="Keep in mind" items={data.cues} />
        <Steps title="Common mistakes" items={data.mistakes} />
        <Steps title="Stay safe" items={data.safety} />

        {data.variations.length ? (
          <View style={{ gap: 8 }}>
            <T kind="heading">Easier and harder</T>
            {data.variations.map((v) => (
              <Pressable
                key={v.kind + v.slug}
                accessibilityRole="button"
                onPress={() =>
                  router.push({ pathname: '/exercise/[slug]', params: { slug: v.slug } })
                }
              >
                <Card style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
                  <T kind="strong" style={{ flex: 1 }}>
                    {v.name}
                  </T>
                  <T kind="small" muted>
                    {v.kind === 'easier' ? 'Easier' : 'Harder'}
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
