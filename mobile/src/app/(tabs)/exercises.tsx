import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useMemo, useState } from 'react';
import { Pressable, ScrollView, View, ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { EQUIPMENT, LEVEL_CARDS } from '@/art/library';
import { ExerciseCard, useRailWidth } from '@/components/ExerciseCard';
import { FilterChips, useFinder } from '@/components/Finder';
import { GroupGrid } from '@/components/GroupGrid';
import { Icon } from '@/components/Icon';
import { CoachStaples } from '@/components/Picks';
import { Heading, Rail } from '@/components/Rail';
import { SearchButton } from '@/components/SearchBox';
import { useTabBarSpace } from '@/components/TabBar';
import { Colored, Strip } from '@/components/Top';
import { T, Title, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { ANY, type Filter, find } from '@/lib/catalog';
import { blend, Colors, gutter, radius, tint, topColor, useStyles, useTheme } from '@/lib/theme';
import type { Library } from '@/lib/types';

const NEWEST = 10;
/** The height of the page's name, before the search sticks. */
const TITLE = 56;
const some = (n: number) => `${n} exercise${n === 1 ? '' : 's'}`;

/** The way in to the library, as on the website: by muscle, what's new, equipment, level.
    Searching and every list are a page of their own (/browse), so going back works. */
export default function Exercises() {
  const s = useStyles(make);
  const theme = useTheme();
  const { c } = theme;
  const gold = topColor('', theme);
  const [stuck, setStuck] = useState(false);
  const edge = useSafeAreaInsets();
  const space = useTabBarSpace();
  const router = useRouter();
  const finder = useFinder();
  const { catalog } = finder;
  const library = useQuery({ queryKey: ['library'], queryFn: () => api<Library>('/library') });
  const card = useRailWidth();

  const browse = (params: { [K in keyof Filter]?: string } & { focus?: string } = {}) =>
    router.push({ pathname: '/browse', params });
  const picked = (filter: Filter) => {
    finder.change(ANY); // this page keeps nothing: the answer is on the next one
    if (JSON.stringify(filter) !== JSON.stringify(ANY)) {
      browse({ ...filter, groups: filter.groups.join() });
    }
  };

  const data = catalog.data;
  const newest = useMemo(() => (data ? find(data, { sort: 'new' }).slice(0, NEWEST) : []), [data]);
  return (
    <View style={{ flex: 1, backgroundColor: c.bg }}>
      <Strip color={stuck ? undefined : gold} />
      <ScrollView
        stickyHeaderIndices={[1]}
        scrollEventThrottle={32}
        onScroll={(e) => setStuck(e.nativeEvent.contentOffset.y > TITLE)}
        contentContainerStyle={{ paddingBottom: edge.bottom + 24 + space }}
      >
        <Colored square color={gold} style={{ height: TITLE, paddingBottom: 0 }}>
          <Title>Exercises</Title>
        </Colored>
        {/* The search stays, and goes plain once the color has scrolled away. */}
        <View style={[s.find, stuck ? s.stuck : { backgroundColor: gold }]}>
          <View style={{ paddingHorizontal: gutter }}>
            <SearchButton label="Search exercises" onPress={() => browse({ focus: '1' })} />
          </View>
          <FilterChips finder={finder} onPicked={picked} />
        </View>
        <View style={{ paddingHorizontal: gutter, paddingTop: 20, gap: 26 }}>
          {library.data ? (
            <GroupGrid groups={library.data.groups} onPick={(groups) => browse({ groups })} />
          ) : null}
          {data ? (
            <>
              <CoachStaples />
              <View style={{ gap: 10 }}>
                <Heading
                  title="New in the library"
                  more="See all"
                  onMore={() => browse({ sort: 'new' })}
                />
                <Rail>
                  {newest.map((x) => (
                    <ExerciseCard key={x.slug} x={x} width={card} />
                  ))}
                </Rail>
              </View>
              <View style={{ gap: 10 }}>
                <Heading title="Equipment" />
                <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
                  {EQUIPMENT.map((kit) => (
                    <KitCard
                      key={kit.key}
                      where={kit.where}
                      color={kit.color}
                      label={data.equipment.find((x) => x.key === kit.key)?.label ?? ''}
                      count={data.items.filter((x) => x.eq.includes(kit.key)).length}
                      onPress={() => browse({ eq: kit.key })}
                    />
                  ))}
                </View>
              </View>
              <View style={{ gap: 10 }}>
                <Heading title="Level" />
                {LEVEL_CARDS.map((level, i) => (
                  <LevelCard
                    key={level.label}
                    {...level}
                    rank={i}
                    count={data.items.filter((x) => x.level === level.label).length}
                    onPress={() => browse({ level: level.label })}
                  />
                ))}
              </View>
              <View style={{ gap: 10 }}>
                <GoTo label="Browse all exercises" onPress={() => browse()} />
                <GoTo label="A–Z list" onPress={() => browse({ sort: 'name' })} />
              </View>
            </>
          ) : (
            <Waiting error={catalog.error} retry={catalog.refetch} />
          )}
        </View>
      </ScrollView>
    </View>
  );
}

function KitCard(props: {
  label: string;
  where: string;
  color: string;
  count: number;
  onPress: () => void;
}) {
  const s = useStyles(make);
  const { c, dark } = useTheme();
  const { label, color, count } = props;
  if (!label || !count) return null;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${label}, ${some(count)}`}
      onPress={props.onPress}
      style={({ pressed }) => [
        s.kit,
        {
          backgroundColor: blend(color, c.surface, dark ? 0.14 : 0.13),
          borderColor: blend(color, c.surface, dark ? 0.4 : 0.32),
        },
        pressed && { opacity: 0.7 },
      ]}
    >
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <T kind="strong" color={blend(color, c.text, 0.5)} style={{ flex: 1 }} numberOfLines={1}>
          {label}
        </T>
        <View style={[s.dot, { backgroundColor: tint(color, dark) }]} />
      </View>
      <View>
        <T kind="label">{some(count)}</T>
        <T kind="note" muted numberOfLines={1}>
          {props.where}
        </T>
      </View>
    </Pressable>
  );
}

const LEVEL_COLORS = ['#2E8A5F', '#C79A1E', '#B23A3A'];

function LevelCard(props: {
  label: string;
  blurb: string;
  rank: number;
  count: number;
  onPress: () => void;
}) {
  const s = useStyles(make);
  const { c, dark } = useTheme();
  const { label, rank, count } = props;
  if (!count) return null;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${label}, ${some(count)}`}
      onPress={props.onPress}
      style={({ pressed }) => [s.wide, pressed && { opacity: 0.7 }]}
    >
      <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 3, height: 26 }}>
        {[11, 18, 26].map((height, i) => (
          <View
            key={height}
            style={{
              ...{ width: 7, height, borderRadius: 3 },
              backgroundColor: i <= rank ? tint(LEVEL_COLORS[rank], dark) : c.borderStrong,
            }}
          />
        ))}
      </View>
      <View style={{ flex: 1 }}>
        <T kind="strong">{label}</T>
        <T kind="note" muted>
          {props.blurb}
        </T>
      </View>
      <T kind="label" muted>
        {some(count)}
      </T>
    </Pressable>
  );
}

function GoTo({ label, onPress }: { label: string; onPress: () => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      style={({ pressed }) => [s.wide, pressed && { opacity: 0.7 }]}
    >
      <T kind="strong" style={{ flex: 1 }}>
        {label}
      </T>
      <Icon name="arrow-right" size={16} color={c.muted} />
    </Pressable>
  );
}

const make = (c: Colors) => ({
  find: {
    paddingTop: 2,
    paddingBottom: 6,
    borderBottomLeftRadius: 30,
    borderBottomRightRadius: 30,
  } as ViewStyle,
  stuck: {
    paddingTop: 8,
    paddingBottom: 0,
    borderBottomLeftRadius: 0,
    borderBottomRightRadius: 0,
    borderBottomWidth: 1,
    borderBottomColor: c.border,
    backgroundColor: c.bg,
  } as ViewStyle,
  kit: {
    ...{ flexGrow: 1, flexBasis: '46%', maxWidth: '49%' },
    ...{ minHeight: 88, paddingHorizontal: 14, paddingVertical: 12 },
    justifyContent: 'space-between',
    gap: 6,
    borderRadius: radius.md,
    borderWidth: 1.5,
  } as ViewStyle,
  dot: { width: 9, height: 9, borderRadius: 5 } as ViewStyle,
  wide: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    minHeight: 54,
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
});
