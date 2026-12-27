import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';

import { SplitFigure } from '@/components/BodyFigure';
import { ExerciseCard, useRailWidth } from '@/components/ExerciseCard';
import { MixLine } from '@/components/MixLine';
import { Picks } from '@/components/Picks';
import { ProgramCard, usePrograms } from '@/components/ProgramCard';
import { Heading, Rail } from '@/components/Rail';
import { SetupButton, SetupCard } from '@/components/Setup';
import { useTabBarSpace } from '@/components/TabBar';
import { Page, T, Waiting } from '@/components/ui';
import { UpNext } from '@/components/UpNext';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { ago, Sessions, upNext } from '@/lib/next';
import { usePrefs } from '@/lib/prefs';
import { homeShelf } from '@/lib/programs';
import { useSaved } from '@/lib/saved';
import { Colors, radius, useStyles, useTheme, wash } from '@/lib/theme';
import { useToday } from '@/lib/today';
import { useWorkout } from '@/lib/workout';

export default function Home() {
  const s = useStyles(make);
  const theme = useTheme();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const { level, env } = usePrefs();
  const { me } = useAuth();
  const hearts = useSaved().data?.exercises ?? [];
  const card = useRailWidth();
  const today = useToday();
  const { data, error, refetch } = useQuery({
    queryKey: ['sessions', level, env],
    // The date isn't in the key: with no signal in the morning, yesterday's answer still holds.
    queryFn: () => api<Sessions>('/sessions', { query: { level, env, date: today } }),
    placeholderData: keepPreviousData,
  });

  const shelf = usePrograms();
  const programs = shelf.data?.items ?? [];
  const { workout, unsent } = useWorkout();
  const { next, days, last } = upNext(data, programs, unsent, today);
  // A workout in progress has its own bar on every screen: nothing else is next then.
  const shown = !workout && (shelf.data || shelf.error) ? next : null;
  const when = (date?: string) => ago(date, today);

  return (
    <Page bottom={useTabBarSpace()}>
      <View>
        <T kind="strong" muted numberOfLines={1}>
          {me?.username ? `Hi, ${me.username}` : 'Hi there'}
        </T>
        <T kind="title" accessibilityRole="header" style={{ fontSize: 25 }}>
          What are we training today?
        </T>
      </View>
      {shown ? null : <SetupCard />}
      {shown ? <UpNext key={shown.trainKey} next={shown} days={days} today={today} /> : null}
      <View style={s.pick}>
        <T kind="heading" style={{ flexGrow: 1 }}>
          {shown ? 'Or pick a session' : 'Pick a session'}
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
                {when(last[card.split]) && card.minutes
                  ? `${card.minutes} min\n${when(last[card.split])}`
                  : `${card.exercises} exercises\n${card.minutes} min`}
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
            {homeShelf(programs).map((p) => (
              <ProgramCard key={p.slug} p={p} />
            ))}
          </Rail>
        </View>
      ) : null}
    </Page>
  );
}

const make = (c: Colors) => ({
  pick: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 } as ViewStyle,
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
