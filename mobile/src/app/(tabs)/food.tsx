import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';

import { Choice } from '@/components/Finder';
import { Icon } from '@/components/Icon';
import { MacroLog } from '@/components/MacroLog';
import { ProgressPanel, type ProgressTab } from '@/components/Progress';
import { Heading, Row } from '@/components/Rail';
import { MACRO_NAMES, MacroName, Rings } from '@/components/Rings';
import { SearchBox } from '@/components/SearchBox';
import { SourcesLink } from '@/components/SourcesLink';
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
  Title,
  Waiting,
} from '@/components/ui';
import { WeeklyCheck } from '@/components/WeeklyCheck';
import { api } from '@/lib/api';
import { newEntryId, useDiary, useFoodDay } from '@/lib/food';
import { maintenance, thousands } from '@/lib/format';
import { ALL, caloriesLeft, FITS, pick, type RecipeFilter, sortOf } from '@/lib/recipes';
import { useRecipes, useSaved } from '@/lib/saved';
import {
  blend,
  Colors,
  gutter,
  MACRO,
  meal as mealWash,
  radius,
  tint,
  useStyles,
  useTheme,
} from '@/lib/theme';
import type { Calculator, Option, Recipe, RecipeSort } from '@/lib/types';

const GOAL: Record<string, string> = { cut: 'Cut', maintain: 'Maintain', bulk: 'Bulk' };
const GOALS = Object.entries(GOAL);

/** The Recipes tab, as on the website: recipes with today's macros on top, and the tracker. */
export default function Food() {
  // In the address, so adding something eaten can come back to the tracker.
  const router = useRouter();
  const params = useLocalSearchParams<{ tab?: string }>();
  const tab = params.tab === 'today' ? 'today' : 'recipes';
  const { day } = useFoodDay();
  const setTab = (next: 'today' | 'recipes') => router.setParams({ tab: next });
  return (
    <Page
      bottom={useTabBarSpace()}
      over={!!day}
      top={
        <>
          <Title>{tab === 'today' ? 'Macros' : 'Recipes'}</Title>
          <Segmented
            label="Recipes or macros"
            options={[
              ['recipes', 'Recipes'],
              ['today', 'Macros'],
            ]}
            value={tab}
            onChange={setTab}
          />
        </>
      }
    >
      {tab === 'today' ? <Today /> : <Recipes onTracker={() => setTab('today')} />}
    </Page>
  );
}

/** Today so far, on top of the recipes: tap a ring to log some, or go to the tracker. */
function Summary({ onTracker }: { onTracker: () => void }) {
  const { c } = useTheme();
  const router = useRouter();
  const { day } = useFoodDay();
  if (!day) return null;
  const { targets, totals } = day;
  if (targets) {
    return (
      <Card style={{ gap: 12 }}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Open the tracker"
          onPress={onTracker}
          hitSlop={{ top: 12, bottom: 10, left: 12, right: 12 }}
          style={({ pressed }) => ({
            flexDirection: 'row',
            alignItems: 'center',
            gap: 6,
            opacity: pressed ? 0.6 : 1,
          })}
        >
          <T kind="label" muted style={{ flex: 1 }}>
            Today · {GOAL[targets.goal] ?? 'Goal'}
          </T>
          <T kind="label" color={c.goldText}>
            Tracker
          </T>
          <Icon name="arrow-right" size={13} color={c.goldText} />
        </Pressable>
        <MacroLog day={day}>
          {(pick) => <Rings totals={totals} targets={targets} onPick={pick} />}
        </MacroLog>
      </Card>
    );
  }
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel="Work out your macros"
      onPress={() => router.push('/targets')}
      style={({ pressed }) => ({ opacity: pressed ? 0.7 : 1 })}
    >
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
    </Pressable>
  );
}

function Today() {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const { day: data, error, refetch } = useFoodDay();
  const { ops, waiting, problem, add, take } = useDiary();
  const [view, setView] = useState<ProgressTab>();
  const queries = useQueryClient();
  const goal = useMutation({
    mutationFn: (next: string) => api<Calculator>('/macros/targets', { body: { goal: next } }),
    onSuccess: (next) => {
      queries.setQueryData(['targets'], next);
      return queries.invalidateQueries({ queryKey: ['food'] });
    },
  });

  if (!data) return <Waiting error={error} retry={refetch} />;
  const { targets, totals } = data;
  return (
    <>
      <Card style={{ gap: 14 }}>
        <MacroLog day={data}>
          {(pick) =>
            targets ? (
              <Rings totals={totals} targets={targets} onPick={pick} />
            ) : (
              <>
                <T kind="big">
                  {thousands(totals.kcal)} <T muted>kcal today</T>
                </T>
                <View style={{ flexDirection: 'row', gap: 10 }}>
                  {MACRO_NAMES.map(([k, label]) => (
                    <Pressable
                      key={k}
                      accessibilityRole="button"
                      accessibilityLabel={`${label}: ${Math.round(totals[k])} grams. Add some`}
                      onPress={() => pick(k)}
                      hitSlop={6}
                      style={({ pressed }) => ({ flex: 1, gap: 5, opacity: pressed ? 0.6 : 1 })}
                    >
                      <MacroName name={k} label={label} plus />
                      <T kind="strong">{Math.round(totals[k])} g</T>
                    </Pressable>
                  ))}
                </View>
              </>
            )
          }
        </MacroLog>
        {targets ? (
          <>
            <Segmented
              label="Your goal"
              options={GOALS}
              value={goal.isPending ? goal.variables : targets.goal}
              onChange={(next) => goal.mutate(next)}
            />
            {goal.error ? (
              <T kind="small" color={c.danger}>
                {goal.error.message}
              </T>
            ) : null}
          </>
        ) : (
          <Button
            title="Work out my targets"
            kind="line"
            icon="pie-chart"
            onPress={() => router.push('/targets')}
          />
        )}
      </Card>

      {data.check ? <WeeklyCheck check={data.check} /> : null}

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
        <T kind="small" muted>
          Nothing logged yet today. Look it up, scan it, or pick one of the recipes.
        </T>
      )}
      <View style={{ gap: 10, marginTop: 6 }}>
        <Heading title="Progress" />
        <ProgressPanel tab={view ?? (targets ? 'intake' : 'weight')} setTab={setView} />
      </View>
      <Numbers goal={targets?.goal} />
    </>
  );
}

/** Every goal's targets side by side, as on the website. */
function Numbers({ goal }: { goal: string | undefined }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const { data } = useQuery({
    queryKey: ['targets'],
    enabled: !!goal,
    queryFn: () => api<Calculator>('/macros/profile'),
  });
  if (!data?.all || !data.targets) return null;
  const cell = { flex: 1, textAlign: 'right' } as const;
  return (
    <View style={{ gap: 10, marginTop: 6 }}>
      <Heading
        title="Your numbers"
        text={maintenance(data.targets)}
        more="Edit"
        onMore={() => router.push('/targets')}
      />
      <View>
        <View style={s.line}>
          <T kind="label" muted style={{ flex: 1.6 }} />
          <T kind="label" muted style={cell}>
            kcal
          </T>
          {MACRO_NAMES.map(([k, label]) => (
            <T key={k} kind="label" muted style={cell}>
              {label}
            </T>
          ))}
        </View>
        {GOALS.map(([key, label]) => {
          const one = data.all?.[key];
          return one ? (
            <View key={key} style={[s.line, key === goal && { backgroundColor: c.inset }]}>
              <T kind="strong" style={{ flex: 1.6, fontSize: 14 }} numberOfLines={1}>
                {label}
                {one.custom ? '*' : ''}
              </T>
              {[thousands(one.kcal), ...MACRO_NAMES.map(([k]) => `${one[k]} g`)].map((text, i) => (
                <T key={i} kind={key === goal ? 'label' : 'small'} style={cell} numberOfLines={1}>
                  {text}
                </T>
              ))}
            </View>
          ) : null;
        })}
        {Object.values(data.all).some((one) => one.custom) ? (
          <T kind="note" muted style={{ paddingTop: 6 }}>
            * set by you
          </T>
        ) : null}
      </View>
      <T kind="small" muted>
        Estimates for healthy adults, not medical advice. <SourcesLink />
      </T>
    </View>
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
  const { data, error, refetch } = useRecipes();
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
  return (
    <>
      <Summary onTracker={onTracker} />
      <View style={{ gap: 8 }}>
        <View style={{ marginBottom: 2 }}>
          <SearchBox
            label="Search recipes or ingredients"
            value={filter.q}
            onChange={(q) => change({ q })}
          />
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
          {hearts.length ? (
            <Chip
              label="Favorites"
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
          {goals.map((g) => (
            <Chip
              key={g.key}
              label={goalLabel(g)}
              on={goal === g.key}
              onPress={() => change({ goal: goal === g.key ? '' : g.key })}
            />
          ))}
        </Row>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingTop: 2 }}>
          <T kind="label" muted accessibilityLiveRegion="polite">
            {shown.length === 1 ? '1 recipe' : `${shown.length} recipes`}
          </T>
          {shown.length < data.items.length || sort ? (
            <Pressable accessibilityRole="button" hitSlop={10} onPress={() => setFilter(ALL)}>
              <T kind="label" style={{ textDecorationLine: 'underline' }}>
                Clear
              </T>
            </Pressable>
          ) : null}
          <View style={{ marginLeft: 'auto', flexShrink: 1 }}>
            <Chip
              label={sort ? sorts.find(([k]) => k === sort)?.[1] : 'Sort: by meal'}
              hint="Sort the recipes"
              icon="chevron-down"
              on={!!sort}
              onPress={() => setOpen(true)}
            />
          </View>
        </View>
      </View>
      {shown.length ? (
        <View style={{ gap: 8 }}>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', columnGap: 12, rowGap: 18 }}>
            {shown.map((r) => (
              <RecipeCard key={r.slug} r={r} lead={lead} />
            ))}
          </View>
        </View>
      ) : (
        <Empty title="No recipe for that" text="Try another word, or fewer filters.">
          <Button title="Show all recipes" kind="line" small onPress={() => setFilter(ALL)} />
        </Empty>
      )}
      <Sheet open={open} onClose={() => setOpen(false)} title="Sort">
        <Choice
          title=""
          options={sorts}
          value={sort}
          onChange={(x) => {
            change({ sort: x });
            setOpen(false);
          }}
        />
      </Sheet>
    </>
  );
}

/** As the website says it. */
const goalLabel = (g: Option) =>
  g.key === 'maintain' ? 'Good to maintain' : `Good for a ${g.label.toLowerCase()}`;

/** A recipe as on the website: its meal's colour, the number it's sorted by, what's in it. */
function RecipeCard({ r, lead }: { r: Recipe; lead: RecipeSort }) {
  const s = useStyles(make);
  const theme = useTheme();
  const { c, dark } = theme;
  const router = useRouter();
  const wide = (useWindowDimensions().width - 2 * gutter - 12) / 2;
  const macros = dark ? MACRO.dark : MACRO.light;
  const other = lead.by === 'protein' ? '' : ` · ${r.protein} g protein`;
  return (
    <Pressable
      accessibilityRole="button"
      onPress={() => router.push({ pathname: '/recipe/[slug]', params: { slug: r.slug } })}
      accessibilityLabel={`${r.name}, ${r.protein} g protein, ${thousands(r.kcal)} kcal`}
      style={({ pressed }) => ({ width: wide, gap: 7, opacity: pressed ? 0.7 : 1 })}
    >
      <View style={[s.dish, { backgroundColor: mealWash(r.color, theme) }]}>
        <View style={{ flexDirection: 'row', alignItems: 'center' }}>
          <T kind="label" color={blend(r.color, c.text, 0.45)} style={{ flex: 1 }}>
            {r.meal_label}
          </T>
          <View style={[s.kcal, { backgroundColor: c.surface }]}>
            <T kind="note">{thousands(r.kcal)} kcal</T>
          </View>
        </View>
        <T kind="big" style={{ fontSize: 32, lineHeight: 38 }}>
          {r[lead.by]}
          <T kind="label">{lead.by === 'lean' ? ' g / 100 kcal' : ` ${lead.unit}`}</T>
        </T>
      </View>
      <View style={{ gap: 2 }}>
        <T kind="strong" numberOfLines={2}>
          {r.name}
        </T>
        <T kind="note" muted>
          {`${r.minutes} min · ${r.servings} serving${r.servings === 1 ? '' : 's'}${other}`}
        </T>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}>
          <View style={[s.dot, { backgroundColor: macros.carbs }]} />
          <T kind="note" muted>
            {r.carbs} g carbs
          </T>
          <View style={[s.dot, { marginLeft: 5, backgroundColor: macros.fat }]} />
          <T kind="note" muted>
            {r.fat} g fat
          </T>
        </View>
      </View>
    </Pressable>
  );
}

const make = (c: Colors) => ({
  line: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    minHeight: 40,
    paddingHorizontal: 8,
    borderRadius: radius.sm,
  } as ViewStyle,
  dish: {
    height: 138,
    justifyContent: 'space-between',
    padding: 12,
    borderRadius: radius.md,
  } as ViewStyle,
  kcal: { paddingHorizontal: 8, paddingVertical: 2, borderRadius: radius.pill } as ViewStyle,
  dot: { width: 8, height: 8, borderRadius: 4 } as ViewStyle,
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
