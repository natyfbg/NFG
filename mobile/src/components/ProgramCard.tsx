import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';

import { api } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import { Colors, radius, useStyles, useTheme } from '@/lib/theme';
import type { ProgramCard as Card } from '@/lib/types';

import { ProgressBar } from './ProgressBar';
import { T, Tag } from './ui';

/** The programs, the one that suits their goal first. */
export function usePrograms() {
  const { goal, level, env } = usePrefs();
  return useQuery({
    queryKey: ['programs', goal, level, env],
    queryFn: () => api<{ items: Card[] }>('/programs', { query: { goal, level, env } }),
    placeholderData: keepPreviousData,
  });
}

/** A program on Home's sideways line, as on the website. */
export function ProgramCard({ p }: { p: Card }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const wide = Math.min(useWindowDimensions().width * 0.78, 320);
  const { progress } = p;
  const facts = [p.for_you && 'For your goal', p.category, p.weeks && `${p.weeks} weeks`];
  return (
    <Pressable
      accessibilityRole="button"
      onPress={() => router.push({ pathname: '/program/[slug]', params: { slug: p.slug } })}
      style={({ pressed }) => [s.card, { width: wide }, pressed && { opacity: 0.8 }]}
    >
      <View style={[s.strip, { backgroundColor: p.accent || c.gold }]} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        {facts.map((fact) => (fact ? <Tag inCard key={fact} label={fact} /> : null))}
      </View>
      <T kind="heading">{p.title}</T>
      {progress ? (
        <>
          <T kind="label">{progress.finished ? 'Finished' : `Next: ${progress.status}`}</T>
          <ProgressBar percent={progress.percent} />
        </>
      ) : (
        <T kind="small" muted numberOfLines={3}>
          {p.summary}
        </T>
      )}
      <T kind="label" color={c.goldText}>
        {!progress ? 'Open program' : progress.finished ? 'Review plan' : 'Continue'} →
      </T>
    </Pressable>
  );
}

const make = (c: Colors) => ({
  card: {
    gap: 10,
    padding: 16,
    paddingTop: 18,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
    overflow: 'hidden',
  } as ViewStyle,
  strip: { position: 'absolute', left: 0, right: 0, top: 0, height: 4 } as ViewStyle,
});
