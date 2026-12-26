import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';

import { SplitFigure } from '@/components/BodyFigure';
import { Icon } from '@/components/Icon';
import { MixLine } from '@/components/MixLine';
import { Picks } from '@/components/Picks';
import { ProgressBar } from '@/components/ProgressBar';
import { SetupButton } from '@/components/Setup';
import { useTabBarSpace } from '@/components/TabBar';
import { IconButton, Page, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import { Colors, radius, useStyles, useTheme, wash } from '@/lib/theme';
import type { ProgramCard, SessionCard } from '@/lib/types';

export default function Home() {
  const s = useStyles(make);
  const theme = useTheme();
  const { c } = theme;
  const router = useRouter();
  const { width } = useWindowDimensions();
  const { level, env } = usePrefs();
  const { data, error, refetch } = useQuery({
    queryKey: ['sessions', level, env],
    queryFn: () => api<{ items: SessionCard[] }>('/sessions', { query: { level, env } }),
    placeholderData: keepPreviousData,
  });

  const programs = useQuery({
    queryKey: ['programs'],
    queryFn: () => api<{ items: ProgramCard[] }>('/programs'),
  });
  const going = programs.data?.items.find((p) => p.progress && !p.progress.finished);

  return (
    <Page top bottom={useTabBarSpace()}>
      <View style={s.brand}>
        <View style={s.mark}>
          <Icon name="mark" size={20} color={c.onGold} />
        </View>
        <T kind="heading" style={{ flex: 1 }}>
          Qiltsim
        </T>
        <IconButton
          icon="journal-check"
          label="My workouts"
          size={22}
          onPress={() => router.push('/mine')}
        />
        <IconButton
          icon="person-circle"
          label="Account and settings"
          size={24}
          onPress={() => router.push('/account')}
        />
      </View>
      <T kind="title" accessibilityRole="header" style={{ fontSize: 25 }}>
        What are we training today?
      </T>
      {going?.progress ? (
        <Pressable
          accessibilityRole="button"
          onPress={() => router.push({ pathname: '/program/[slug]', params: { slug: going.slug } })}
          style={({ pressed }) => [s.going, pressed && { opacity: 0.8 }]}
        >
          <View style={{ flex: 1, gap: 6 }}>
            <T kind="label" muted numberOfLines={1}>
              {going.title}
            </T>
            <T kind="strong">Next: {going.progress.status}</T>
            <ProgressBar percent={going.progress.percent} />
          </View>
          <Icon name="chevron-right" size={14} color={c.muted} />
        </Pressable>
      ) : null}
      <View style={s.pick}>
        <T kind="heading" style={{ flexGrow: 1 }}>
          Pick a session
        </T>
        <SetupButton />
      </View>
      {data ? (
        <View style={s.grid}>
          {data.items.map((card) => (
            <Pressable
              key={card.key}
              accessibilityRole="button"
              accessibilityLabel={`${card.label}: ${card.covers}`}
              onPress={() => router.push({ pathname: '/session/[key]', params: { key: card.key } })}
              style={({ pressed }) => [
                s.card,
                { backgroundColor: wash(card.color, theme) },
                !theme.dark && { borderColor: 'transparent' },
                pressed && { opacity: 0.8 },
              ]}
            >
              <View style={s.figure} pointerEvents="none">
                <SplitFigure split={card.split} color={card.color} size={width < 360 ? 68 : 84} />
              </View>
              <T kind="heading">{card.label}</T>
              <T kind="small" muted style={{ marginTop: 'auto', fontSize: 12, lineHeight: 16 }}>
                {card.exercises} exercises{'\n'}
                {card.minutes} min
              </T>
            </Pressable>
          ))}
        </View>
      ) : (
        <Waiting error={error} retry={refetch} />
      )}
      <MixLine />
      <Picks />
    </Page>
  );
}

const make = (c: Colors) => ({
  pick: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 } as ViewStyle,
  brand: { flexDirection: 'row', alignItems: 'center', gap: 10 } as ViewStyle,
  mark: {
    width: 32,
    height: 32,
    borderRadius: 9,
    backgroundColor: c.gold,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
  going: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    padding: 14,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  // Every session at once, two in a row: its name and size left, its muscles right.
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 9 } as ViewStyle,
  card: {
    flexGrow: 1,
    flexBasis: '46%',
    height: 94,
    paddingVertical: 12,
    paddingHorizontal: 14,
    overflow: 'hidden',
    borderRadius: radius.lg - 2,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  figure: { position: 'absolute', right: -10, bottom: -4 } as ViewStyle,
});
