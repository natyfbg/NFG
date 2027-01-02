import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useWindowDimensions, View, ViewStyle } from 'react-native';

import { useFavorites } from '@/components/Favorites';
import { MixLine } from '@/components/MixLine';
import { Picks } from '@/components/Picks';
import { ProgramPoster } from '@/components/Poster';
import { usePrograms } from '@/components/ProgramCard';
import { Heading, Rail } from '@/components/Rail';
import { SessionTile } from '@/components/SessionTile';
import { SetupButton, SetupCard } from '@/components/Setup';
import { useTabBarSpace } from '@/components/TabBar';
import { ThingCard } from '@/components/Thing';
import { Page, T, Waiting } from '@/components/ui';
import { UpNext } from '@/components/UpNext';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { ago, Sessions, upNext } from '@/lib/next';
import { usePrefs } from '@/lib/prefs';
import { homeShelf } from '@/lib/programs';
import { useToday } from '@/lib/today';
import { useWorkout } from '@/lib/workout';

export default function Home() {
  const router = useRouter();
  const { width } = useWindowDimensions();
  const { level, env } = usePrefs();
  const { me } = useAuth();
  const hearts = useFavorites().things;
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
    <Page
      bottom={useTabBarSpace()}
      color={shown?.color}
      top={
        <>
          <View>
            <T kind="strong" muted numberOfLines={1}>
              {me?.username ? `Hi, ${me.username}` : 'Hi there'}
            </T>
            <T kind="title" accessibilityRole="header" style={{ fontSize: 39, lineHeight: 40 }}>
              What are we training today?
            </T>
          </View>
          {shown ? (
            <UpNext key={shown.trainKey} next={shown} days={days} today={today} />
          ) : (
            <SetupCard />
          )}
        </>
      }
    >
      <View style={s.pick}>
        <T kind="heading" style={{ flexGrow: 1 }}>
          {shown ? 'Or pick a session' : 'Pick a session'}
        </T>
        <SetupButton />
      </View>
      {data ? (
        <View style={s.grid}>
          {data.items.map((card) => (
            <SessionTile
              key={card.key}
              card={card}
              size={width < 360 ? 68 : 84}
              text={
                when(last[card.split]) && card.minutes
                  ? `${card.minutes} min\n${when(last[card.split])}`
                  : `${card.exercises} exercises\n${card.minutes} min`
              }
              onPress={() => router.push({ pathname: '/session/[key]', params: { key: card.key } })}
            />
          ))}
        </View>
      ) : (
        <Waiting error={error} retry={refetch} />
      )}
      <MixLine />
      <Picks />
      {hearts.length ? (
        <View style={{ gap: 10 }}>
          <Heading
            title="Favorites"
            more="See all"
            onMore={() => router.push({ pathname: '/mine', params: { tab: 'favorites' } })}
          />
          <Rail>
            {hearts.slice(0, 12).map((t) => (
              <ThingCard key={t.key} of={t} />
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
              <ProgramPoster row key={p.slug} p={p} />
            ))}
          </Rail>
        </View>
      ) : null}
    </Page>
  );
}

const s = {
  pick: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 } as ViewStyle,
  // Every session at once, two in a row: its name and size left, its muscles right.
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 9 } as ViewStyle,
};
