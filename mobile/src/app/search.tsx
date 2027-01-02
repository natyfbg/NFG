import { useQuery } from '@tanstack/react-query';
import { type Href, useLocalSearchParams, useRouter } from 'expo-router';
import { useDeferredValue, useMemo, useRef, useState } from 'react';
import {
  Pressable,
  ScrollView,
  ScrollViewInstance,
  useWindowDimensions,
  View,
  ViewStyle,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { ExerciseCard } from '@/components/ExerciseCard';
import { GroupGrid } from '@/components/GroupGrid';
import { Icon } from '@/components/Icon';
import { usePrograms } from '@/components/ProgramCard';
import { Heading } from '@/components/Rail';
import { SearchBox } from '@/components/SearchBox';
import { Head } from '@/components/Top';
import { KeyboardRoom, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { useCoach } from '@/lib/coach';
import { useCatalog, useRecipes } from '@/lib/saved';
import { type Group, type Kind, look, withCoach } from '@/lib/search';
import { Colors, gutter, radius, tint, useStyles, useTheme } from '@/lib/theme';
import type { Library } from '@/lib/types';

const GAP = 12;
const TITLES: Record<Kind, string> = {
  pages: 'Go to',
  sessions: 'Sessions',
  exercises: 'Exercises',
  programs: 'Programs',
  recipes: 'Recipes',
};

/** One search over everything, as on the website, but while they type and with no signal. */
export default function Search() {
  const { c } = useTheme();
  const edge = useSafeAreaInsets();
  const router = useRouter();
  const start = useLocalSearchParams<{ q?: string }>().q ?? '';
  const [typed, setTyped] = useState(start);
  const [all, setAll] = useState<Kind[]>([]);
  const page = useRef<ScrollViewInstance>(null);
  const [past, setPast] = useState(false);
  const catalog = useCatalog();
  const programs = usePrograms().data?.items;
  const recipes = useRecipes().data?.items;
  const coach = useCoach().data?.items;
  const library = useQuery({ queryKey: ['library'], queryFn: () => api<Library>('/library') });

  const q = useDeferredValue(typed.trim());
  const found = useMemo(
    () =>
      look(q, {
        catalog: catalog.data && withCoach(catalog.data, coach ?? []),
        programs: programs ?? [],
        recipes: recipes ?? [],
      }),
    [q, catalog.data, coach, programs, recipes],
  );
  const type = (text: string) => {
    setTyped(text);
    setAll([]);
    page.current?.scrollTo({ y: 0, animated: false });
  };
  const browse = (params: { q?: string; groups?: string }) =>
    router.push({ pathname: '/browse', params });
  return (
    <KeyboardRoom>
      <Head past={past}>
        <SearchBox
          label="Exercises, programs, recipes"
          value={typed}
          onChange={type}
          focus={start ? undefined : '1'}
        />
      </Head>
      <ScrollView
        ref={page}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode="on-drag"
        scrollEventThrottle={32}
        onScroll={(e) => setPast(e.nativeEvent.contentOffset.y > 6)}
        contentContainerStyle={{
          paddingTop: 18,
          paddingHorizontal: gutter,
          paddingBottom: edge.bottom + 24,
          gap: 24,
        }}
      >
        {found.instead ? (
          <T muted accessibilityLiveRegion="polite" style={{ marginBottom: -10 }}>
            Nothing for “{q}”. Here’s <T kind="strong">{found.instead}</T>.
          </T>
        ) : null}
        {q && !found.groups.length ? (
          catalog.data ? (
            <T muted accessibilityLiveRegion="polite">
              Nothing for “{q}”. Try a muscle (“chest”), equipment (“dumbbell”), a goal (“fat loss”)
              or a food (“chicken”).
            </T>
          ) : (
            <Waiting error={catalog.error} retry={catalog.refetch} />
          )
        ) : null}
        {found.groups.map((group) => (
          <Results
            key={group.kind}
            group={group}
            all={all.includes(group.kind)}
            onAll={() =>
              // Exercises have a page of their own, with filters.
              group.kind === 'exercises'
                ? browse(found.q ? { q: found.q } : {})
                : setAll([...all, group.kind])
            }
          />
        ))}
        {!found.groups.length && library.data ? (
          <GroupGrid groups={library.data.groups} onPick={(groups) => browse({ groups })} />
        ) : null}
      </ScrollView>
    </KeyboardRoom>
  );
}

/** What was found of one kind: exercises as the cards they are everywhere, the rest a line each. */
function Results({ group, all, onAll }: { group: Group; all: boolean; onAll: () => void }) {
  const wide = (useWindowDimensions().width - 2 * gutter - GAP) / 2;
  const { kind, items, first } = group;
  const many = all ? items.length : first;
  return (
    <View style={{ gap: 10 }}>
      <Heading
        title={TITLES[kind]}
        more={items.length > many ? `All ${items.length}` : undefined}
        onMore={onAll}
      />
      {kind === 'exercises' ? (
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', columnGap: GAP, rowGap: 18 }}>
          {group.items.slice(0, many).map((x) => (
            <ExerciseCard key={x.slug} x={x} width={wide} />
          ))}
        </View>
      ) : (
        <View style={{ gap: 8 }}>
          {lines(group)
            .slice(0, many)
            .map((line) => (
              <Line key={line.id} {...line} />
            ))}
        </View>
      )}
    </View>
  );
}

const PAGES: Record<string, Href> = {
  macros: { pathname: '/food', params: { tab: 'today' } },
  mixer: '/mix',
  mine: '/mine',
  account: '/account',
};

type LineProps = { title: string; about: string; color: string; to: Href };

function lines(group: Exclude<Group, { kind: 'exercises' }>): ({ id: string } & LineProps)[] {
  if (group.kind === 'pages') {
    return group.items
      .filter((p) => PAGES[p.key])
      .map((p) => ({ id: p.key, title: p.name, about: p.about, color: '', to: PAGES[p.key] }));
  }
  if (group.kind === 'sessions') {
    return group.items.map((s) => ({
      ...{ id: s.key, title: s.name, about: s.about, color: s.color },
      to: s.coach
        ? { pathname: '/coach/[slug]', params: { slug: s.key } }
        : { pathname: '/session/[key]', params: { key: s.key } },
    }));
  }
  if (group.kind === 'programs') {
    return group.items.map((p) => ({
      ...{ id: p.slug, title: p.title, color: p.accent },
      about: [p.weeks && `${p.weeks} weeks`, p.goal || p.category].filter(Boolean).join(' · '),
      to: { pathname: '/program/[slug]', params: { slug: p.slug } },
    }));
  }
  return group.items.map((r) => ({
    ...{ id: r.slug, title: r.name, color: r.color },
    about: `${r.meal_label} · ${r.protein} g protein · ${r.kcal} kcal`,
    to: { pathname: '/recipe/[slug]', params: { slug: r.slug } },
  }));
}

function Line({ title, about, color, to }: LineProps) {
  const s = useStyles(make);
  const { c, dark } = useTheme();
  const router = useRouter();
  return (
    <Pressable
      accessibilityRole="link"
      onPress={() => router.push(to)}
      style={({ pressed }) => [s.line, pressed && { opacity: 0.7 }]}
    >
      {color ? <View style={[s.dot, { backgroundColor: tint(color, dark) }]} /> : null}
      <View style={{ flex: 1, gap: 1 }}>
        <T kind="strong">{title}</T>
        {about ? (
          <T kind="small" muted>
            {about}
          </T>
        ) : null}
      </View>
      <Icon name="chevron-right" size={14} color={c.muted} />
    </Pressable>
  );
}

const make = (c: Colors) => ({
  line: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 58,
    paddingVertical: 10,
    paddingHorizontal: 14,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  dot: { width: 10, height: 10, borderRadius: 5 } as ViewStyle,
});
