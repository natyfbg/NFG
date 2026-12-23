import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { Pressable, View, ViewStyle } from 'react-native';

import { SplitFigure } from '@/components/BodyFigure';
import { Icon } from '@/components/Icon';
import { Setup } from '@/components/Setup';
import { Page, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import { Colors, radius, useStyles, useTheme } from '@/lib/theme';
import type { SessionCard } from '@/lib/types';

export default function Home() {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const { level, env } = usePrefs();
  const { data, error, refetch } = useQuery({
    queryKey: ['sessions', level, env],
    queryFn: () => api<{ items: SessionCard[] }>('/sessions', { query: { level, env } }),
    placeholderData: keepPreviousData,
  });

  return (
    <Page top>
      <View style={s.brand}>
        <View style={s.mark}>
          <Icon name="mark" size={20} color={c.onGold} />
        </View>
        <T kind="heading">Qiltsim</T>
      </View>
      <T kind="title" accessibilityRole="header">
        What are you training?
      </T>
      <Setup />
      {data ? (
        <View style={s.grid}>
          {data.items.map((card) => (
            <Pressable
              key={card.key}
              accessibilityRole="button"
              accessibilityLabel={`${card.label}: ${card.covers}`}
              onPress={() => router.push({ pathname: '/session/[key]', params: { key: card.key } })}
              style={({ pressed }) => [s.card, pressed && { opacity: 0.8 }]}
            >
              <View style={s.figure}>
                <SplitFigure split={card.split} color={card.color} size={116} />
              </View>
              <T kind="heading">{card.label}</T>
              <T kind="small" muted numberOfLines={2} style={{ minHeight: 40 }}>
                {card.covers}
              </T>
              <T kind="label" muted>
                {card.exercises} exercises · {card.minutes} min
              </T>
            </Pressable>
          ))}
        </View>
      ) : (
        <Waiting error={error} retry={refetch} />
      )}
    </Page>
  );
}

const make = (c: Colors) => ({
  brand: { flexDirection: 'row', alignItems: 'center', gap: 10 } as ViewStyle,
  mark: {
    width: 32,
    height: 32,
    borderRadius: 9,
    backgroundColor: c.gold,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 } as ViewStyle,
  card: {
    flexGrow: 1,
    flexBasis: '46%',
    maxWidth: '50%',
    padding: 14,
    gap: 3,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  figure: { alignItems: 'center', marginBottom: 6 } as ViewStyle,
});
