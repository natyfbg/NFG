import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { Pressable, View } from 'react-native';

import { ProgressBar } from '@/components/ProgressBar';
import { useTabBarSpace } from '@/components/TabBar';
import { Card, Empty, Page, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { legible, tint, useTheme } from '@/lib/theme';
import type { ProgramCard } from '@/lib/types';

/** 3, 4, 5 -> "3–5 days a week" */
const days = (list: number[]) => {
  if (!list.length) return '';
  const [low, high] = [Math.min(...list), Math.max(...list)];
  return low === high ? `${low} days a week` : `${low}–${high} days a week`;
};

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
          <Card style={{ gap: 8, borderTopWidth: 5, borderTopColor: tint(p.accent, theme.dark) }}>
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
            <T kind="label" muted>
              {[days(p.days_per_week), p.session_minutes ? `about ${p.session_minutes} min` : '']
                .filter(Boolean)
                .join(' · ')}
            </T>
            {p.progress ? (
              <View style={{ gap: 6, paddingTop: 4 }}>
                <ProgressBar percent={p.progress.percent} />
                <T kind="label">
                  {p.progress.finished ? 'Finished' : `Next: ${p.progress.status}`}
                </T>
              </View>
            ) : null}
          </Card>
        </Pressable>
      ))}
    </Page>
  );
}
