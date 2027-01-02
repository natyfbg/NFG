import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  FlatList,
  FlatListInstance,
  NativeScrollEvent,
  NativeSyntheticEvent,
  Pressable,
  ScrollView,
  SectionList,
  SectionListInstance,
  useWindowDimensions,
  View,
  ViewStyle,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { GROUPS } from '@/art/mixer';
import { Thumb } from '@/components/BodyFigure';
import { ExerciseCard } from '@/components/ExerciseCard';
import { FilterChips, useFinder } from '@/components/Finder';
import { Icon } from '@/components/Icon';
import { SearchBox } from '@/components/SearchBox';
import { OwnSwipe } from '@/components/SwipeBack';
import { Head } from '@/components/Top';
import { Button, Empty, KeyboardRoom, T, Waiting } from '@/components/ui';
import { ANY, type Filter } from '@/lib/catalog';
import { Colors, gutter, radius, useStyles, useTheme } from '@/lib/theme';
import type { CatalogEntry } from '@/lib/types';

const GAP = 12;
const ROW_GAP = 8;
const colorOf = (key: string) => GROUPS.find((g) => g.key === key)?.color;

/** Every list of exercises: a search, one muscle, what's new, or all of them. What's asked
    for comes in the address; the filters on the page change it from there. */
export default function Browse() {
  const { c } = useTheme();
  const edge = useSafeAreaInsets();
  const asked = useLocalSearchParams<Record<string, string>>();
  const { focus, groups, q, ...rest } = asked;
  const finder = useFinder(
    { ...(rest as Partial<Filter>), groups: groups ? groups.split(',') : [] },
    q,
  );
  const { catalog, items, filter, typed } = finder;
  const [past, setPast] = useState(false);
  // One muscle picked: its color, as on the website.
  const color = filter.groups.length === 1 ? colorOf(filter.groups[0]) : undefined;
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

  // Every row is as tall as the next, so the list knows where a letter is before it has drawn
  // what's in between.
  const tall = useTall();
  const places = useMemo(() => {
    const all: { index: number; offset: number; length: number }[] = [];
    let offset = tall.count;
    const add = (length: number) => {
      all.push({ index: all.length, offset, length });
      offset += length;
    };
    for (const { data } of letters ?? []) {
      add(tall.letter);
      data.forEach(() => add(tall.row + ROW_GAP));
      add(0); // the end of a section counts too
    }
    return all;
  }, [letters, tall.count, tall.letter, tall.row]);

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
    scrollEventThrottle: 32,
    onScroll: (e: NativeSyntheticEvent<NativeScrollEvent>) =>
      setPast(e.nativeEvent.contentOffset.y > 6),
    contentContainerStyle: {
      paddingTop: letters ? 0 : 14,
      paddingHorizontal: gutter,
      paddingBottom: edge.bottom + 24,
    },
    ListHeaderComponent: items.length ? (
      <T kind="strong" accessibilityLiveRegion="polite" style={{ height: tall.count }}>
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
      <Head past={past} color={color} style={{ paddingHorizontal: 0, paddingBottom: 6, gap: 0 }}>
        <View style={{ paddingHorizontal: gutter }}>
          <SearchBox value={typed} onChange={finder.setTyped} focus={focus} />
        </View>
        <FilterChips finder={finder} />
      </Head>
      {letters && letters.length > 1 ? (
        <Letters
          all={letters.map((x) => x.title)}
          onPress={(sectionIndex) =>
            rows.current?.scrollToLocation({ sectionIndex, itemIndex: 0, animated: false })
          }
        />
      ) : null}
      {letters ? (
        <SectionList
          ref={rows}
          {...shared}
          getItemLayout={(_, i) => places[i] ?? { index: i, offset: 0, length: 0 }}
          sections={letters}
          keyExtractor={(x) => x.slug}
          renderItem={({ item }) => <Row x={item} height={tall.row} />}
          renderSectionHeader={({ section }) => (
            <T kind="heading" style={{ height: tall.letter, paddingTop: 6, backgroundColor: c.bg }}>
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

/** The first letters there are, to jump to. */
function Letters({ all, onPress }: { all: string[]; onPress: (i: number) => void }) {
  const s = useStyles(make);
  return (
    <OwnSwipe>
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        keyboardShouldPersistTaps="handled"
        style={{ flexGrow: 0, flexShrink: 0 }}
        contentContainerStyle={{ gap: 6, paddingHorizontal: gutter, paddingVertical: 10 }}
      >
        {all.map((letter, i) => (
          <Pressable
            key={letter}
            accessibilityRole="button"
            accessibilityLabel={`Go to ${letter}`}
            hitSlop={{ top: 4, bottom: 4, left: 3, right: 3 }}
            onPress={() => onPress(i)}
            style={({ pressed }) => [s.letter, pressed && { opacity: 0.6 }]}
          >
            <T kind="label">{letter}</T>
          </Pressable>
        ))}
      </ScrollView>
    </OwnSwipe>
  );
}

/** How tall the parts of the A–Z list are, with the text as big as the phone has it. */
function useTall() {
  const big = Math.min(useWindowDimensions().fontScale, 1.5);
  return {
    count: Math.round(22 * big + 10),
    letter: Math.round(25 * big + 12),
    row: Math.round(Math.max(56, 66 * big) + 18), // two lines for the name, one under it
  };
}

function Row({ x, height }: { x: CatalogEntry; height: number }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  return (
    <Pressable
      accessibilityRole="button"
      onPress={() => router.push({ pathname: '/exercise/[slug]', params: { slug: x.slug } })}
      style={({ pressed }) => [s.row, { height, opacity: pressed ? 0.7 : 1 }]}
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
  letter: {
    width: 36,
    height: 36,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    marginBottom: ROW_GAP,
    paddingLeft: 10,
    paddingRight: 14,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
});
