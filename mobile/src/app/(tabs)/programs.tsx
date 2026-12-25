import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { Pressable, View } from 'react-native';

import { Icon } from '@/components/Icon';
import { ProgressBar } from '@/components/ProgressBar';
import { useTabBarSpace } from '@/components/TabBar';
import { Card, Empty, Page, T, Tag, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { legible, tint, useTheme } from '@/lib/theme';
import type { ProgramCard } from '@/lib/types';

/** 3, 4, 5 -> "3–5 days a week" */
const days = (list: number[]) => {
  if (!list.length) return '';
  const [low, high] = [Math.min(...list), Math.max(...list)];
  return low === high ? `${low} days a week` : `${low}–${high} days a week`;
};

const strip = { position: 'absolute', left: 0, right: 0, top: 0, height: 4 } as const;

export default function Programs() {
  const router = useRouter();
  const theme = useTheme();
  const { data, error, refetch } = useQuery({
    queryKey: ['programs'],
    queryFn: () => api<{ items: ProgramCard[] }>('/programs'),
  });
  return (
    <Page top bottom={useTabBarSpace()}>
      <T kind="title" accessibilityRole="header">
        Programs
      </T>
      {data?.items.length ? (
        <T muted style={{ marginTop: -10 }}>
          A plan for every week, so you don’t have to decide what to train each day.
        </T>
      ) : null}
      {!data ? <Waiting error={error} retry={refetch} /> : null}
      {data && !data.items.length ? (
        <Empty title="None yet" text="Programs are on their way. Sessions on Home work today." />
      ) : null}
      {data?.items.map((p) => (
        <Pressable
          key={p.slug}
          accessibilityRole="button"
          onPress={() => router.push({ pathname: '/program/[slug]', params: { slug: p.slug } })}
          style={({ pressed }) => pressed && { opacity: 0.8 }}
        >
          <Card style={{ gap: 10, paddingTop: 20, overflow: 'hidden' }}>
            {/* A strip of its own: a thick border bends around the card's corners. */}
            <View style={[strip, { backgroundColor: tint(p.accent, theme.dark) }]} />
            <View style={{ flexDirection: 'row', gap: 12 }}>
              <View style={{ flex: 1, gap: 6 }}>
                {p.goal ? (
                  <T kind="label" color={legible(p.accent, theme)}>
                    {p.goal}
                  </T>
                ) : null}
                <T kind="heading">{p.title}</T>
              </View>
              {p.weeks ? (
                <View style={{ alignItems: 'center' }}>
                  <T kind="title" color={legible(p.accent, theme)}>
                    {p.weeks}
                  </T>
                  <T kind="label" muted style={{ marginTop: -4 }}>
                    weeks
                  </T>
                </View>
              ) : null}
            </View>
            {p.summary ? (
              <T kind="small" muted numberOfLines={3}>
                {p.summary}
              </T>
            ) : null}
            {p.progress ? null : (
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
                {[days(p.days_per_week), p.session_minutes ? `About ${p.session_minutes} min` : '']
                  .filter(Boolean)
                  .map((fact) => (
                    <Tag key={fact} label={fact} />
                  ))}
              </View>
            )}
            {p.progress ? (
              <View style={{ gap: 6, paddingTop: 4 }}>
                <ProgressBar percent={p.progress.percent} />
                <T kind="label">
                  {p.progress.finished ? 'Finished' : `Next: ${p.progress.status}`}
                </T>
              </View>
            ) : null}
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
              <T kind="strong" color={theme.c.goldText}>
                {!p.progress ? 'Open plan' : p.progress.finished ? 'Review plan' : 'Continue'}
              </T>
              <Icon name="arrow-right" size={15} color={theme.c.goldText} />
            </View>
          </Card>
        </Pressable>
      ))}
    </Page>
  );
}
