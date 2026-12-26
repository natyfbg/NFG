import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';

import { SplitFigure } from '@/components/BodyFigure';
import { ExerciseCard, useRailWidth } from '@/components/ExerciseCard';
import { Icon } from '@/components/Icon';
import { MixLine } from '@/components/MixLine';
import { Picks } from '@/components/Picks';
import { ProgramCard, usePrograms } from '@/components/ProgramCard';
import { ProgressBar } from '@/components/ProgressBar';
import { Heading, Rail } from '@/components/Rail';
import { SetupButton, SetupCard } from '@/components/Setup';
import { useTabBarSpace } from '@/components/TabBar';
import { IconButton, Page, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { usePrefs } from '@/lib/prefs';
import { useSaved } from '@/lib/saved';
import { Colors, radius, useStyles, useTheme, wash } from '@/lib/theme';
import type { SessionCard } from '@/lib/types';

export default function Home() {
  const s = useStyles(make);
  const theme = useTheme();
  const { c } = theme;
  const router = useRouter();
  const { width } = useWindowDimensions();
  const { level, env } = usePrefs();
  const { me } = useAuth();
  const hearts = useSaved().data?.exercises ?? [];
  const card = useRailWidth();
  const { data, error, refetch } = useQuery({
    queryKey: ['sessions', level, env],
    queryFn: () => api<{ items: SessionCard[] }>('/sessions', { query: { level, env } }),
    placeholderData: keepPreviousData,
  });

  const programs = usePrograms().data?.items ?? [];
  const going = programs.find((p) => p.progress && !p.progress.finished);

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
          icon="search"
          label="Search exercises"
          size={20}
          onPress={() => router.push({ pathname: '/browse', params: { focus: '1' } })}
        />
        <IconButton
          icon="journal-check"
          label="My workouts"
          size={22}
          onPress={() => router.push('/mine')}
        />
        <Avatar onPress={() => router.push('/account')} />
      </View>
      <View>
        <T kind="strong" muted numberOfLines={1}>
          {me?.username ? `Hi, ${me.username}` : 'Hi there'}
        </T>
        <T kind="title" accessibilityRole="header" style={{ fontSize: 25 }}>
          What are we training today?
        </T>
      </View>
      <SetupCard />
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
      {hearts.length ? (
        <View style={{ gap: 10 }}>
          <Heading title="Saved" />
          <Rail>
            {hearts.slice(0, 10).map((x) => (
              <ExerciseCard key={x.slug} x={x} width={card} />
            ))}
          </Rail>
        </View>
      ) : null}
      {programs.length ? (
        <View style={{ gap: 10 }}>
          <Heading
            title="Coach’s Plans"
            more="All programs"
            onMore={() => router.navigate('/programs')}
          />
          <Rail>
            {programs.map((p) => (
              <ProgramCard key={p.slug} p={p} />
            ))}
          </Rail>
        </View>
      ) : null}
    </Page>
  );
}

/** Their initial in gold, like on the website; a figure for a guest. */
function Avatar({ onPress }: { onPress: () => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const { me } = useAuth();
  const label = 'Account and settings';
  if (!me?.username) {
    return <IconButton icon="person-circle" label={label} size={24} onPress={onPress} />;
  }
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={onPress}
      hitSlop={8}
      style={({ pressed }) => [s.avatar, pressed && { opacity: 0.7 }]}
    >
      <T kind="strong" color={c.onGold}>
        {me.username[0].toUpperCase()}
      </T>
    </Pressable>
  );
}

const make = (c: Colors) => ({
  pick: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 } as ViewStyle,
  brand: { flexDirection: 'row', alignItems: 'center', gap: 8 } as ViewStyle,
  avatar: {
    width: 32,
    height: 32,
    marginLeft: 2,
    borderRadius: 16,
    backgroundColor: c.gold,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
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
