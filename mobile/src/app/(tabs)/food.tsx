import { useQuery } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, View, ViewStyle } from 'react-native';

import { Choice, FilterButton } from '@/components/Finder';
import { Icon } from '@/components/Icon';
import { MACRO_NAMES, MacroName, Rings } from '@/components/Rings';
import { SearchBox } from '@/components/SearchBox';
import { useTabBarSpace } from '@/components/TabBar';
import {
  Button,
  Card,
  Chip,
  Empty,
  IconButton,
  Page,
  Segmented,
  Sheet,
  T,
  Waiting,
} from '@/components/ui';
import { api } from '@/lib/api';
import { newEntryId, useDiary, useFoodDay } from '@/lib/food';
import { thousands } from '@/lib/format';
import { ALL, caloriesLeft, FITS, pick, type RecipeFilter, sortOf } from '@/lib/recipes';
import { useSaved } from '@/lib/saved';
import { Colors, gutter, radius, tint, useStyles, useTheme, meal as mealWash } from '@/lib/theme';
import type { Option, RecipeList } from '@/lib/types';

const GOAL: Record<string, string> = { cut: 'Cut', maintain: 'Maintain', bulk: 'Bulk' };

/** The Recipes tab, as on the website: recipes with today's macros on top, and the tracker. */
export default function Food() {
  // In the address, so adding something eaten can come back to the tracker.
  const router = useRouter();
  const params = useLocalSearchParams<{ tab?: string }>();
  const tab = params.tab === 'today' ? 'today' : 'recipes';
  const setTab = (next: 'today' | 'recipes') => router.setParams({ tab: next });
  return (
    <Page top bottom={useTabBarSpace()}>
      <T kind="title" accessibilityRole="header">
        {tab === 'today' ? 'Macros' : 'Recipes'}
      </T>
      <Segmented
        label="Recipes or macros"
        options={[
          ['recipes', 'Recipes'],
          ['today', 'Macros'],
        ]}
        value={tab}
        onChange={setTab}
      />
      {tab === 'today' ? <Today /> : <Recipes onTracker={() => setTab('today')} />}
    </Page>
  );
}

/** Today so far, on top of the recipes: one tap to the tracker. */
function Summary({ onTracker }: { onTracker: () => void }) {
  const { c } = useTheme();
  const router = useRouter();
  const { day } = useFoodDay();
  if (!day) return null;
  const { targets, totals } = day;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={
        targets
          ? `Today: ${thousands(totals.kcal)} of ${thousands(targets.kcal)} calories. Open the tracker`
          : 'Work out your macros'
      }
      onPress={targets ? onTracker : () => router.push('/targets')}
      style={({ pressed }) => ({ opacity: pressed ? 0.7 : 1 })}
    >
      {targets ? (
        <Card style={{ gap: 12 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
            <T kind="label" muted style={{ flex: 1 }}>
              Today · {GOAL[targets.goal] ?? 'Goal'}
            </T>
            <T kind="label" color={c.goldText}>
              Tracker
            </T>
            <Icon name="arrow-right" size={13} color={c.goldText} />
          </View>
          <Rings totals={totals} targets={targets} />
        </Card>
      ) : (
        <Card style={{ flexDirection: 'row', alignItems: 'center', gap: 14 }}>
          <Icon name="pie-chart" size={24} color={c.goldText} />
          <View style={{ flex: 1, gap: 2 }}>
            <T kind="strong">Work out your macros</T>
            <T kind="small" muted>
              Your daily calories, protein, carbs and fat. One minute.
            </T>
          </View>
          <Icon name="arrow-right" size={16} color={c.goldText} />
        </Card>
      )}
    </Pressable>
  );
}

function Today() {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const { day: data, error, refetch } = useFoodDay();
  const { ops, waiting, problem, add, take } = useDiary();

  if (!data) return <Waiting error={error} retry={refetch} />;
  const { targets, totals } = data;
  return (
    <>
      <Card style={{ gap: 14 }}>
        {targets ? (
          <Rings totals={totals} targets={targets} />
        ) : (
          <>
            <T kind="title">
              {thousands(totals.kcal)} <T muted>kcal today</T>
            </T>
            <View style={{ flexDirection: 'row', gap: 10 }}>
              {MACRO_NAMES.map(([k, label]) => (
                <View key={k} style={{ flex: 1, gap: 5 }}>
                  <MacroName name={k} label={label} />
                  <T kind="strong">{Math.round(totals[k])} g</T>
                </View>
              ))}
            </View>
          </>
        )}
        <View style={{ marginBottom: -8 }}>
          {targets ? (
            <Go
              title={`${GOAL[targets.goal] ?? 'Goal'} targets${targets.custom ? ', set by you' : ''}`}
              action="Change"
              onPress={() => router.push('/targets')}
            />
          ) : (
            <Button
              title="Work out my targets"
              kind="line"
              icon="pie-chart"
              style={{ marginBottom: 12 }}
              onPress={() => router.push('/targets')}
            />
          )}
          <Go title="Weight and progress" action="Open" onPress={() => router.push('/progress')} />
        </View>
      </Card>

      <View style={{ flexDirection: 'row', gap: 10 }}>
        <Button
          title="Add food"
          icon="plus-lg"
          style={{ flex: 1 }}
          onPress={() => router.push('/add-food')}
        />
        <Button
          title="Scan"
          label="Scan a barcode"
          icon="upc-scan"
          kind="line"
          onPress={() => router.push({ pathname: '/add-food', params: { scan: '1' } })}
        />
      </View>

      {problem ? (
        <T kind="small" color={c.danger} accessibilityLiveRegion="polite">
          {problem}
        </T>
      ) : null}
      {data.recent?.length ? (
        <View style={{ gap: 6, marginTop: -4 }}>
          <T kind="label" muted>
            Add again
          </T>
          <Row>
            {data.recent.map((e) => (
              <Chip
                key={`${e.name}${e.kcal}`}
                label={`${e.name.length > 26 ? `${e.name.slice(0, 25).trim()}…` : e.name} · ${thousands(e.kcal)}`}
                hint={`Add ${e.name} again, ${thousands(e.kcal)} kcal`}
                icon="plus-lg"
                onPress={() => add({ ...e, id: newEntryId(), client: undefined })}
              />
            ))}
          </Row>
        </View>
      ) : null}
      {data.entries.length ? (
        <View style={{ gap: 8 }}>
          <T kind="heading">Eaten today</T>
          {data.entries.map((e) => (
            <View key={e.client ?? e.id} style={s.entry}>
              <Pressable
                accessibilityRole={e.recipe ? 'button' : 'text'}
                disabled={!e.recipe}
                onPress={() =>
                  router.push({ pathname: '/recipe/[slug]', params: { slug: e.recipe ?? '' } })
                }
                style={({ pressed }) => ({ flex: 1, opacity: pressed ? 0.6 : 1 })}
              >
                <T kind="strong" numberOfLines={2}>
                  {e.name}
                </T>
                <T kind="small" muted>
                  {[
                    waiting && ops.some((o) => o.id === e.id) ? 'Waiting for signal' : '',
                    e.servings && e.servings !== 1 ? `${e.servings} servings` : '',
                    `${thousands(e.kcal)} kcal`,
                    `${Math.round(e.protein)} g protein`,
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </T>
              </Pressable>
              <IconButton
                icon="x-lg"
                size={14}
                color={c.muted}
                label={`Remove ${e.name}`}
                onPress={() => take(e.id)}
              />
            </View>
          ))}
        </View>
      ) : (
        <Empty title="Nothing logged yet" text="Look it up, scan it, or pick one of the recipes." />
      )}
    </>
  );
}

/** A line in a card that leads somewhere. */
function Go(props: { title: string; action: string; onPress: () => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  return (
    <Pressable accessibilityRole="button" onPress={props.onPress} style={s.link}>
      <T kind="label" style={{ flex: 1 }}>
        {props.title}
      </T>
      <T kind="label" color={c.goldText}>
        {props.action}
      </T>
    </Pressable>
  );
}

function Recipes({ onTracker }: { onTracker: () => void }) {
  const s = useStyles(make);
  const theme = useTheme();
  const { c, dark } = theme;
  const router = useRouter();
  const [filter, setFilter] = useState(ALL);
  const [open, setOpen] = useState(false);
  const hearts = useSaved().data?.recipes ?? [];
  const change = (next: Partial<RecipeFilter>) => setFilter((old) => ({ ...old, ...next }));
  const { data, error, refetch } = useQuery({
    queryKey: ['recipes'],
    staleTime: 60 * 60 * 1000,
    queryFn: () => api<RecipeList>('/recipes'),
  });
  const today = useFoodDay();
  if (!data) return <Waiting error={error} retry={refetch} />;
  const left = caloriesLeft(data, today.day);
  const shown = pick(data, filter, left, hearts);
  const lead = sortOf(data, filter.sort);
  const { meal, tag, goal, sort } = filter;
  const sorts: [string, string][] = [
    ['', 'By meal'],
    ...(left === null ? [] : [[FITS, `Fits the ${thousands(left)} kcal left today`] as const]),
    ...(data.sorts ?? []).map((x) => [x.key, x.label] as const),
  ].map(([k, label]) => [k, label]);
  const goals = data.goals ?? [];
  const on = [sort, goal].filter(Boolean).length;
  const drop = (label: string | undefined, next: Partial<RecipeFilter>) =>
    label ? (
      <Chip label={label} icon="x-lg" hint={`Remove ${label}`} on onPress={() => change(next)} />
    ) : null;
  return (
    <>
      <Summary onTracker={onTracker} />
      <View style={{ gap: 8 }}>
        <View style={{ flexDirection: 'row', gap: 8, marginBottom: 2 }}>
          <View style={{ flex: 1 }}>
            <SearchBox
              label="Search recipes or ingredients"
              value={filter.q}
              onChange={(q) => change({ q })}
            />
          </View>
          <FilterButton on={on} onPress={() => setOpen(true)} />
        </View>
        <Row>
          <Chip label="All" on={!meal} onPress={() => change({ meal: '' })} />
          {data.meals.map((m) => (
            <Chip
              key={m.key}
              label={m.label}
              dot={tint(m.color, dark)}
              on={meal === m.key}
              onPress={() => change({ meal: meal === m.key ? '' : m.key })}
            />
          ))}
        </Row>
        <Row>
          {drop(sorts.find(([k]) => k && k === sort)?.[1], { sort: '' })}
          {drop(goalLabel(goals.find((g) => g.key === goal)), { goal: '' })}
          {hearts.length ? (
            <Chip
              label="Saved"
              icon="heart-fill"
              on={filter.saved}
              onPress={() => change({ saved: !filter.saved })}
            />
          ) : null}
          {data.tags.map((t) => (
            <Chip
              key={t.key}
              label={t.label}
              on={tag === t.key}
              onPress={() => change({ tag: tag === t.key ? '' : t.key })}
            />
          ))}
        </Row>
      </View>
      {shown.length ? (
        <View style={{ gap: 8 }}>
          {shown.length < data.items.length ? (
            <T kind="label" muted accessibilityLiveRegion="polite">
              {shown.length === 1 ? '1 recipe' : `${shown.length} recipes`}
            </T>
          ) : null}
          {shown.map((r) => (
            <Pressable
              key={r.slug}
              accessibilityRole="button"
              onPress={() => router.push({ pathname: '/recipe/[slug]', params: { slug: r.slug } })}
              accessibilityLabel={`${r.name}, ${r.protein} g protein, ${thousands(r.kcal)} kcal`}
              style={({ pressed }) => [s.entry, s.recipe, pressed && { opacity: 0.7 }]}
            >
              <View style={[s.protein, { backgroundColor: mealWash(r.color, theme) }]}>
                <T kind="title" style={{ fontSize: 22, lineHeight: 26 }}>
                  {r[lead.by]}
                </T>
                <T kind="label" style={{ fontSize: 11, lineHeight: 14 }}>
                  {lead.by === 'lean' ? 'g / 100 kcal' : lead.unit}
                </T>
              </View>
              <View style={{ flex: 1, gap: 2 }}>
                <T kind="strong" numberOfLines={2}>
                  {r.name}
                </T>
                <T kind="small" muted>
                  {[
                    lead.by === 'minutes' ? '' : `${r.minutes} min`,
                    lead.by === 'kcal' ? '' : `${thousands(r.kcal)} kcal`,
                    lead.by === 'protein' ? '' : `${r.protein} g protein`,
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </T>
              </View>
              <Icon name="chevron-right" size={13} color={c.muted} />
            </Pressable>
          ))}
        </View>
      ) : (
        <Empty title="No recipe for that" text="Try another word, or fewer filters.">
          <Button title="Show all recipes" kind="line" small onPress={() => setFilter(ALL)} />
        </Empty>
      )}
      <Sheet
        open={open}
        onClose={() => setOpen(false)}
        title="Sort and filter"
        footer={
          <View style={{ flexDirection: 'row', gap: 8 }}>
            <Button
              title="Clear all"
              kind="line"
              disabled={!on}
              onPress={() => change({ sort: '', goal: '' })}
            />
            <Button
              title={`Show ${shown.length}`}
              label={`Show ${shown.length} recipes`}
              style={{ flex: 1 }}
              onPress={() => setOpen(false)}
            />
          </View>
        }
      >
        <Choice title="Sort" options={sorts} value={sort} onChange={(x) => change({ sort: x })} />
        {goals.length ? (
          <Choice
            title="Good for"
            options={[['', 'Any goal'], ...goals.map((g) => [g.key, g.label] as const)]}
            value={goal}
            onChange={(x) => change({ goal: x })}
          />
        ) : null}
      </Sheet>
    </>
  );
}

/** As the website says it. */
const goalLabel = (g: Option | undefined) =>
  g && (g.key === 'maintain' ? 'Good to maintain' : `Good for a ${g.label.toLowerCase()}`);

/** Chips that scroll sideways to the edge of the screen. */
function Row({ children }: { children: React.ReactNode }) {
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      style={{ marginHorizontal: -gutter, flexGrow: 0 }}
      contentContainerStyle={{ gap: 8, paddingHorizontal: gutter }}
    >
      {children}
    </ScrollView>
  );
}

const make = (c: Colors) => ({
  link: {
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: 46,
    borderTopWidth: 1,
    borderTopColor: c.border,
  } as ViewStyle,
  recipe: { padding: 8, paddingRight: 14 } as ViewStyle,
  protein: {
    width: 74,
    height: 66,
    borderRadius: radius.sm,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
  entry: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    minHeight: 64,
    paddingLeft: 14,
    paddingRight: 10,
    paddingVertical: 10,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
});
