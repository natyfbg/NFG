import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useDeferredValue, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Pressable,
  ScrollView,
  TextInput,
  TextStyle,
  View,
  ViewStyle,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Thumb } from '@/components/BodyFigure';
import { GroupGrid } from '@/components/GroupGrid';
import { Icon } from '@/components/Icon';
import { useTabBarSpace } from '@/components/TabBar';
import { Chip, Empty, IconButton, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { Colors, font, gutter, radius, tint, useStyles, useTheme } from '@/lib/theme';
import type { Exercise, ExercisePage, Library } from '@/lib/types';

export default function Exercises() {
  const s = useStyles(make);
  const { c, dark } = useTheme();
  const edge = useSafeAreaInsets();
  const space = useTabBarSpace();
  const router = useRouter();
  const [typed, setTyped] = useState('');
  const [group, setGroup] = useState('');
  const q = useDeferredValue(typed.trim());

  const library = useQuery({ queryKey: ['library'], queryFn: () => api<Library>('/library') });
  const list = useInfiniteQuery({
    queryKey: ['exercises', q, group],
    queryFn: ({ pageParam }) =>
      api<ExercisePage>('/exercises', { query: { q, group, page: pageParam, per_page: 30 } }),
    initialPageParam: 1,
    getNextPageParam: (last) => (last.page < last.pages ? last.page + 1 : undefined),
    placeholderData: keepPreviousData,
  });
  const items = list.data?.pages.flatMap((p) => p.items) ?? [];
  const landing = !q && !group;

  const row = ({ item }: { item: Exercise }) => (
    <Pressable
      accessibilityRole="button"
      onPress={() => router.push({ pathname: '/exercise/[slug]', params: { slug: item.slug } })}
      style={({ pressed }) => [s.row, pressed && { opacity: 0.7 }]}
    >
      <Thumb works={item.works} color={item.group?.color ?? c.muted} />
      <View style={{ flex: 1, gap: 2 }}>
        <T kind="strong" numberOfLines={2}>
          {item.name}
        </T>
        <T kind="small" muted numberOfLines={1}>
          {[item.group?.label, item.equipment].filter(Boolean).join(' · ')}
        </T>
      </View>
      <Icon name="chevron-right" size={14} color={c.muted} />
    </Pressable>
  );

  return (
    <View style={{ flex: 1, backgroundColor: c.bg, paddingTop: edge.top + 12 }}>
      <View style={{ paddingHorizontal: gutter, gap: 12 }}>
        <T kind="title" accessibilityRole="header">
          Exercises
        </T>
        <View style={s.search}>
          <Icon name="search" size={17} color={c.muted} />
          <TextInput
            accessibilityLabel="Search exercises"
            placeholder="Search exercises"
            placeholderTextColor={c.muted}
            value={typed}
            onChangeText={setTyped}
            autoCorrect={false}
            returnKeyType="search"
            style={s.input}
          />
          {typed ? (
            <IconButton icon="x-lg" label="Clear search" size={14} onPress={() => setTyped('')} />
          ) : null}
        </View>
      </View>
      {landing ? (
        <View style={{ height: 12 }} />
      ) : (
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          keyboardShouldPersistTaps="handled"
          style={{ flexGrow: 0, flexShrink: 0 }}
          contentContainerStyle={{ gap: 8, paddingHorizontal: gutter, paddingVertical: 12 }}
        >
          <Chip label="All" on={!group} onPress={() => setGroup('')} />
          {library.data?.groups.map((g) => (
            <Chip
              key={g.key}
              label={g.label}
              dot={tint(g.color, dark)}
              on={g.key === group}
              onPress={() => setGroup(g.key === group ? '' : g.key)}
            />
          ))}
        </ScrollView>
      )}
      <FlatList
        data={items}
        keyExtractor={(x) => x.slug}
        renderItem={row}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode="on-drag"
        contentContainerStyle={{
          paddingHorizontal: gutter,
          paddingBottom: edge.bottom + 24 + space,
          gap: 8,
        }}
        ListHeaderComponent={
          landing && library.data ? (
            <GroupGrid groups={library.data.groups} onPick={setGroup} />
          ) : undefined
        }
        onEndReachedThreshold={0.8}
        onEndReached={() => list.hasNextPage && !list.isFetching && list.fetchNextPage()}
        ListEmptyComponent={
          list.data ? (
            <Empty title="Nothing found" text="Try fewer words, or another muscle." />
          ) : (
            <Waiting error={list.error} retry={list.refetch} />
          )
        }
        ListFooterComponent={
          list.isFetchingNextPage ? (
            <ActivityIndicator color={c.muted} style={{ margin: 16 }} />
          ) : undefined
        }
      />
    </View>
  );
}

const make = (c: Colors) => ({
  search: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    minHeight: 50,
    paddingLeft: 14,
    paddingRight: 4,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.borderStrong,
    backgroundColor: c.surface,
  } as ViewStyle,
  input: {
    flex: 1,
    minWidth: 0,
    minHeight: 48,
    color: c.text,
    fontFamily: font.medium,
    fontSize: 16,
  } as TextStyle,
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 10,
    paddingRight: 14,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
});
