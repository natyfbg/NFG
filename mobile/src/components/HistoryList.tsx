import { useInfiniteQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { Pressable, RefreshControl, SectionList, View, ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from '@/lib/api';
import { month, shortDay } from '@/lib/dates';
import { summary } from '@/lib/outbox';
import { usePrefs } from '@/lib/prefs';
import { Colors, gutter, radius, useStyles, useTheme } from '@/lib/theme';
import type { HistoryEntry, HistoryPage } from '@/lib/types';
import { useWorkout } from '@/lib/workout';

import { Icon } from './Icon';
import { Button, Empty, T, Waiting } from './ui';

/** Every finished workout, the newest first; `waiting` are still only on this phone. */
export function useHistory() {
  const { units } = usePrefs();
  const { unsent } = useWorkout();
  const list = useInfiniteQuery({
    queryKey: ['history', 'list', units],
    queryFn: ({ pageParam }) =>
      api<HistoryPage>('/workouts/history', { query: { units, before: pageParam } }),
    initialPageParam: '',
    getNextPageParam: (last) => last.before ?? undefined,
  });
  const waiting: HistoryEntry[] = unsent
    .map((u) => summary(u.workout, u.client_id, u.finished_at))
    .reverse();
  const entries = [...waiting, ...(list.data?.pages.flatMap((p) => p.items) ?? [])];
  return { list, entries, waiting };
}

export function HistoryRow({ item, waiting }: { item: HistoryEntry; waiting: boolean }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const [day, date] = shortDay(item.date);
  return (
    <Pressable
      accessibilityRole="button"
      onPress={() => router.push({ pathname: '/workout/[id]', params: { id: item.id } })}
      style={({ pressed }) => [s.row, pressed && { opacity: 0.7 }]}
    >
      <View style={s.date}>
        <T kind="label" muted>
          {day}
        </T>
        <T kind="heading">{date}</T>
      </View>
      <View style={{ flex: 1, gap: 2 }}>
        <T kind="strong" numberOfLines={2}>
          {item.title}
        </T>
        <T kind="small" muted>
          {[
            waiting ? 'Waiting for signal' : '',
            `${item.minutes || '<1'} min`,
            `${item.sets} ${item.sets === 1 ? 'set' : 'sets'}`,
            item.volume,
          ]
            .filter(Boolean)
            .join(' · ')}
        </T>
      </View>
      {item.bests ? (
        <View style={s.best}>
          <Icon name="trophy" size={13} color={c.goldText} />
          <T kind="label" color={c.goldText}>
            {item.bests}
          </T>
        </View>
      ) : null}
      <Icon name="chevron-right" size={13} color={c.muted} />
    </Pressable>
  );
}

export function HistoryList() {
  const { c } = useTheme();
  const edge = useSafeAreaInsets();
  const router = useRouter();
  const { list, entries, waiting } = useHistory();

  const sections: { title: string; data: HistoryEntry[] }[] = [];
  for (const entry of entries) {
    const title = month(entry.date);
    if (sections.at(-1)?.title !== title) sections.push({ title, data: [] });
    sections.at(-1)?.data.push(entry);
  }

  return (
    <SectionList
      style={{ flex: 1, backgroundColor: c.bg }}
      contentContainerStyle={{
        paddingHorizontal: gutter,
        paddingBottom: edge.bottom + 24,
      }}
      sections={sections}
      keyExtractor={(x) => x.id}
      stickySectionHeadersEnabled={false}
      refreshControl={
        <RefreshControl
          refreshing={list.isRefetching && !list.isFetchingNextPage}
          onRefresh={() => void list.refetch()}
          tintColor={c.muted}
          colors={[c.onGold]}
          progressBackgroundColor={c.gold}
        />
      }
      onEndReached={() => list.hasNextPage && !list.isFetching && list.fetchNextPage()}
      ListEmptyComponent={
        list.data ? (
          <Empty title="No workouts yet" text="Finish one and it shows up here, with every set.">
            <Button title="Pick a session" small onPress={() => router.navigate('/')} />
          </Empty>
        ) : (
          <Waiting error={list.error} retry={list.refetch} />
        )
      }
      renderSectionHeader={({ section }) => (
        <T kind="label" muted style={{ paddingTop: 14, paddingBottom: 8 }}>
          {section.title}
        </T>
      )}
      renderItem={({ item }) => (
        <View style={{ marginBottom: 8 }}>
          <HistoryRow item={item} waiting={waiting.includes(item)} />
        </View>
      )}
    />
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    padding: 14,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  date: { width: 38, alignItems: 'center' } as ViewStyle,
  best: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 9,
    paddingVertical: 5,
    borderRadius: radius.pill,
    backgroundColor: c.goldSoft,
  } as ViewStyle,
});
