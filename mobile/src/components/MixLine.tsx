import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, View, ViewStyle } from 'react-native';

import { GROUPS } from '@/art/mixer';
import { api } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import { gutter, tint, useTheme } from '@/lib/theme';
import type { Mix } from '@/lib/types';
import { buzz } from '@/lib/workout';

import { Icon } from './Icon';
import { Button, Chip, T } from './ui';

/** The website's limit: the oldest pick makes room for the next one. */
export const MOST = 6;

/** The Muscle Mixer on one line: pick muscles, see the workout they give, build it. */
export function MixLine() {
  const { c, dark } = useTheme();
  const { level, env } = usePrefs();
  const router = useRouter();
  const [picked, setPicked] = useState<string[]>([]);
  // The Mixer's own question, so its page opens with the answer already there.
  const { data } = useQuery({
    queryKey: ['mix', level, env, picked],
    queryFn: () => api<Mix>('/mix', { query: { level, env, g: picked } }),
    enabled: picked.length > 0,
    placeholderData: keepPreviousData,
    gcTime: 30 * 60 * 1000,
  });
  const names = picked.length && data ? data.tiers.flatMap((t) => t.items.map((i) => i.name)) : [];
  const toggle = (key: string) => {
    buzz('tick');
    setPicked((old) =>
      old.includes(key) ? old.filter((k) => k !== key) : [...old, key].slice(-MOST),
    );
  };
  const open = () => router.push({ pathname: '/mix', params: { g: picked.join(',') } });
  return (
    <View style={{ gap: 6 }}>
      <View style={head}>
        <T kind="heading" style={{ flex: 1 }}>
          Or mix muscles
        </T>
        {picked.length ? (
          <Button title="Build" small onPress={open} />
        ) : (
          <Pressable
            accessibilityRole="button"
            hitSlop={10}
            onPress={() => router.push('/mix')}
            style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}
          >
            <T kind="label" muted>
              Tap the body
            </T>
            <Icon name="chevron-right" size={12} color={c.muted} />
          </Pressable>
        )}
      </View>
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        style={{ marginHorizontal: -gutter, flexGrow: 0 }}
        contentContainerStyle={{ gap: 8, paddingHorizontal: gutter, paddingVertical: 2 }}
      >
        {GROUPS.map((g) => (
          <Chip
            key={g.key}
            label={g.label}
            dot={tint(g.color, dark)}
            on={picked.includes(g.key)}
            onPress={() => toggle(g.key)}
          />
        ))}
      </ScrollView>
      {names.length ? (
        <View style={{ marginTop: 4 }}>
          <T kind="strong">
            {names.length} {names.length === 1 ? 'exercise' : 'exercises'} · {data?.minutes} min
          </T>
          <T kind="small" muted numberOfLines={2}>
            {names.join(', ')}
          </T>
        </View>
      ) : null}
    </View>
  );
}

const head: ViewStyle = { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 42 };
