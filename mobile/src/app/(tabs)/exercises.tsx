import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useEffect, useRef } from 'react';
import { FlatList, FlatListInstance, Pressable, View, ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Thumb } from '@/components/BodyFigure';
import { FinderBar, useFinder } from '@/components/Finder';
import { GroupGrid } from '@/components/GroupGrid';
import { Icon } from '@/components/Icon';
import { useTabBarSpace } from '@/components/TabBar';
import { Button, Empty, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { ANY } from '@/lib/catalog';
import { Colors, gutter, radius, useStyles, useTheme } from '@/lib/theme';
import type { CatalogEntry, Library } from '@/lib/types';

export default function Exercises() {
  const s = useStyles(make);
  const { c } = useTheme();
  const edge = useSafeAreaInsets();
  const space = useTabBarSpace();
  const router = useRouter();
  const finder = useFinder();
  const { catalog, items, plain } = finder;
  const library = useQuery({ queryKey: ['library'], queryFn: () => api<Library>('/library') });

  // Another question, another list: from its top.
  const list = useRef<FlatListInstance>(null);
  useEffect(() => {
    list.current?.scrollToOffset({ offset: 0, animated: false });
  }, [finder.filter]);

  const row = ({ item }: { item: CatalogEntry }) => (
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
      <T
        kind="title"
        accessibilityRole="header"
        style={{ paddingHorizontal: gutter, paddingBottom: 12 }}
      >
        Exercises
      </T>
      <FinderBar finder={finder} muscles={!plain} />
      <FlatList
        ref={list}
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
          plain && library.data ? (
            <GroupGrid
              groups={library.data.groups}
              onPick={(key) => finder.change({ groups: [key] })}
            />
          ) : items.length ? (
            <T kind="label" muted accessibilityLiveRegion="polite">
              {items.length === 1 ? '1 exercise' : `${items.length} exercises`}
            </T>
          ) : undefined
        }
        ListEmptyComponent={
          catalog.data ? (
            <Empty title="Nothing found" text="Try fewer words or filters, or another muscle.">
              <Button
                title="Clear search and filters"
                kind="line"
                small
                onPress={() => {
                  finder.setTyped('');
                  finder.change(ANY);
                }}
              />
            </Empty>
          ) : (
            <Waiting error={catalog.error} retry={catalog.refetch} />
          )
        }
      />
    </View>
  );
}

const make = (c: Colors) => ({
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
