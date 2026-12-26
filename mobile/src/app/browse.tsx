import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useMemo, useRef } from 'react';
import {
  FlatList,
  FlatListInstance,
  Pressable,
  SectionList,
  SectionListInstance,
  useWindowDimensions,
  View,
  ViewStyle,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Thumb } from '@/components/BodyFigure';
import { ExerciseCard } from '@/components/ExerciseCard';
import { FilterChips, useFinder } from '@/components/Finder';
import { Icon } from '@/components/Icon';
import { SearchBox } from '@/components/SearchBox';
import { Button, Empty, KeyboardRoom, T, Waiting } from '@/components/ui';
import { ANY, type Filter } from '@/lib/catalog';
import { Colors, gutter, radius, useStyles, useTheme } from '@/lib/theme';
import type { CatalogEntry } from '@/lib/types';

const GAP = 12;

/** Every list of exercises: a search, one muscle, what's new, or all of them. What's asked
    for comes in the address; the filters on the page change it from there. */
export default function Browse() {
  const { c } = useTheme();
  const edge = useSafeAreaInsets();
  const asked = useLocalSearchParams<Record<string, string>>();
  const { focus, groups, ...rest } = asked;
  const finder = useFinder({
    ...(rest as Partial<Filter>),
    groups: groups ? groups.split(',') : [],
  });
  const { catalog, items, filter, typed } = finder;
  const wide = (useWindowDimensions().width - 2 * gutter - GAP) / 2;
  // A–Z by itself is a list to run through, under its letters; everything else is pictures.
  const letters = useMemo(() => {
    if (filter.sort !== 'name') return null;
    const by = new Map<string, CatalogEntry[]>();
    for (const x of items) {
      const first = x.name[0].toUpperCase();
      const letter = /[A-Z]/.test(first) ? first : '#';
      by.set(letter, [...(by.get(letter) ?? []), x]);
    }
    return [...by].map(([title, data]) => ({ title, data }));
  }, [filter.sort, items]);

  // Another question, another list: from its top.
  const cards = useRef<FlatListInstance>(null);
  const rows = useRef<SectionListInstance>(null);
  useEffect(() => {
    cards.current?.scrollToOffset({ offset: 0, animated: false });
    rows.current?.getScrollResponder()?.scrollTo({ y: 0, animated: false });
  }, [filter, typed]);

  const shared = {
    keyboardShouldPersistTaps: 'handled',
    keyboardDismissMode: 'on-drag',
    contentContainerStyle: { paddingHorizontal: gutter, paddingBottom: edge.bottom + 24 },
    ListHeaderComponent: items.length ? (
      <T kind="strong" accessibilityLiveRegion="polite" style={{ paddingBottom: 10 }}>
        {items.length === 1 ? '1 exercise' : `${items.length} exercises`}
      </T>
    ) : undefined,
    ListEmptyComponent: catalog.data ? (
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
    ),
  } as const;
  return (
    <KeyboardRoom>
      <View style={{ paddingHorizontal: gutter, paddingTop: 4, backgroundColor: c.bg }}>
        <SearchBox value={typed} onChange={finder.setTyped} focus={!!focus} />
      </View>
      <FilterChips finder={finder} />
      {letters ? (
        <SectionList
          ref={rows}
          {...shared}
          sections={letters}
          keyExtractor={(x) => x.slug}
          renderItem={({ item }) => <Row x={item} />}
          renderSectionHeader={({ section }) => (
            <T kind="heading" style={{ paddingVertical: 6, backgroundColor: c.bg }}>
              {section.title}
            </T>
          )}
          stickySectionHeadersEnabled
        />
      ) : (
        <FlatList
          ref={cards}
          {...shared}
          data={items}
          keyExtractor={(x) => x.slug}
          renderItem={({ item }) => <ExerciseCard x={item} width={wide} />}
          numColumns={2}
          columnWrapperStyle={{ gap: GAP, paddingBottom: 18 }}
          initialNumToRender={6}
          windowSize={7}
        />
      )}
    </KeyboardRoom>
  );
}

function Row({ x }: { x: CatalogEntry }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  return (
    <Pressable
      accessibilityRole="button"
      onPress={() => router.push({ pathname: '/exercise/[slug]', params: { slug: x.slug } })}
      style={({ pressed }) => [s.row, pressed && { opacity: 0.7 }]}
    >
      <Thumb works={x.works} color={x.group?.color ?? c.muted} />
      <View style={{ flex: 1, gap: 2 }}>
        <T kind="strong" numberOfLines={2}>
          {x.name}
        </T>
        <T kind="small" muted numberOfLines={1}>
          {[x.equipment, x.level].filter(Boolean).join(' · ')}
        </T>
      </View>
      <Icon name="chevron-right" size={14} color={c.muted} />
    </Pressable>
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    marginBottom: 8,
    padding: 10,
    paddingRight: 14,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
});
