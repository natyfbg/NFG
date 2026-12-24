import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, View, ViewStyle } from 'react-native';

import { Icon } from '@/components/Icon';
import { ProgressBar } from '@/components/ProgressBar';
import { useTabBarSpace } from '@/components/TabBar';
import {
  Button,
  Card,
  Chip,
  Empty,
  Field,
  IconButton,
  Page,
  Segmented,
  Sheet,
  T,
  Waiting,
} from '@/components/ui';
import { api } from '@/lib/api';
import { thousands } from '@/lib/format';
import { localDay } from '@/lib/outbox';
import { Colors, gutter, radius, tint, useStyles, useTheme, meal as mealWash } from '@/lib/theme';
import type { FoodDay, FoodEntry, Macros, Recipe, RecipeList } from '@/lib/types';

const GOAL: Record<string, string> = { cut: 'Cut', maintain: 'Maintain', bulk: 'Bulk' };
const MACROS: [keyof Macros, string][] = [
  ['protein', 'Protein'],
  ['carbs', 'Carbs'],
  ['fat', 'Fat'],
];

export default function Food() {
  // In the address, so adding a recipe can come back to Today.
  const router = useRouter();
  const params = useLocalSearchParams<{ tab?: string }>();
  const tab = params.tab === 'recipes' ? 'recipes' : 'today';
  const setTab = (next: 'today' | 'recipes') => router.setParams({ tab: next });
  return (
    <Page top bottom={useTabBarSpace()}>
      <T kind="title" accessibilityRole="header">
        Food
      </T>
      <Segmented
        label="Food"
        options={[
          ['today', 'Today'],
          ['recipes', 'Recipes'],
        ]}
        value={tab}
        onChange={setTab}
      />
      {tab === 'today' ? <Today onRecipes={() => setTab('recipes')} /> : <Recipes />}
    </Page>
  );
}

function Today({ onRecipes }: { onRecipes: () => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const queries = useQueryClient();
  const [adding, setAdding] = useState(false);
  const date = localDay(new Date());
  const key = ['food', date];
  const { data, error, refetch } = useQuery({
    queryKey: key,
    queryFn: () => api<FoodDay>('/macros/today', { query: { date } }),
  });
  const remove = useMutation({
    mutationFn: (entry: FoodEntry) => api(`/macros/log/${entry.id}`, { method: 'DELETE' }),
    onSuccess: () => queries.invalidateQueries({ queryKey: ['food'] }),
  });

  if (!data) return <Waiting error={error} retry={refetch} />;
  const { targets, totals } = data;
  const left = targets ? Math.round(targets.kcal - totals.kcal) : 0;
  return (
    <>
      <Card style={{ gap: 14 }}>
        <View>
          <T kind="title">
            {targets ? thousands(Math.abs(left)) : thousands(totals.kcal)}{' '}
            <T muted>{!targets ? 'kcal today' : left >= 0 ? 'kcal left' : 'kcal over'}</T>
          </T>
          {targets ? (
            <T kind="small" muted>
              {thousands(totals.kcal)} of {thousands(targets.kcal)} eaten
            </T>
          ) : null}
        </View>
        {targets ? <ProgressBar percent={(totals.kcal / targets.kcal) * 100} /> : null}
        <View style={{ flexDirection: 'row', gap: 14 }}>
          {MACROS.map(([k, label]) => (
            <View key={k} style={{ flex: 1, gap: 5 }}>
              <T kind="label" muted>
                {label}
              </T>
              <T kind="strong">
                {Math.round(totals[k])}
                {targets ? <T kind="small" muted>{` / ${targets[k]} g`}</T> : ' g'}
              </T>
              {targets ? <ProgressBar percent={(totals[k] / (targets[k] || 1)) * 100} /> : null}
            </View>
          ))}
        </View>
        {targets ? (
          <Pressable
            accessibilityRole="button"
            onPress={() => router.push('/targets')}
            style={s.link}
          >
            <T kind="label" style={{ flex: 1 }}>
              {GOAL[targets.goal] ?? 'Goal'} targets{targets.custom ? ', set by you' : ''}
            </T>
            <T kind="label" color={c.goldText}>
              Change
            </T>
          </Pressable>
        ) : (
          <Button
            title="Work out my targets"
            kind="line"
            icon="pie-chart"
            onPress={() => router.push('/targets')}
          />
        )}
      </Card>

      <View style={{ flexDirection: 'row', gap: 10 }}>
        <Button
          title="Add food"
          icon="plus-lg"
          style={{ flex: 1 }}
          onPress={() => setAdding(true)}
        />
        <Button title="Recipes" kind="line" style={{ flex: 1 }} onPress={onRecipes} />
      </View>

      {remove.error ? (
        <T kind="small" color={c.danger}>
          {remove.error.message}
        </T>
      ) : null}
      {data.entries.length ? (
        <View style={{ gap: 8 }}>
          <T kind="heading">Eaten today</T>
          {data.entries.map((e) => (
            <View key={e.id} style={s.entry}>
              <View style={{ flex: 1 }}>
                <T kind="strong" numberOfLines={2}>
                  {e.name}
                </T>
                <T kind="small" muted>
                  {[
                    e.servings && e.servings !== 1 ? `${e.servings} servings` : '',
                    `${thousands(e.kcal)} kcal`,
                    `${Math.round(e.protein)} g protein`,
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </T>
              </View>
              <IconButton
                icon="x-lg"
                size={14}
                color={c.muted}
                label={`Remove ${e.name}`}
                onPress={() => remove.mutate(e)}
              />
            </View>
          ))}
        </View>
      ) : (
        <Empty title="Nothing logged yet" text="Add what you ate, or pick one of the recipes." />
      )}
      <AddFood open={adding} onClose={() => setAdding(false)} date={date} />
    </>
  );
}

function AddFood({ open, onClose, date }: { open: boolean; onClose: () => void; date: string }) {
  const queries = useQueryClient();
  const blank = { name: '', kcal: '', protein: '', carbs: '', fat: '' };
  const [form, setForm] = useState(blank);
  const add = useMutation({
    mutationFn: () => api('/macros/log', { body: { ...form, date } }),
    onSuccess: () => {
      setForm(blank);
      onClose();
      return queries.invalidateQueries({ queryKey: ['food'] });
    },
  });
  const number = (key: 'kcal' | 'protein' | 'carbs' | 'fat', label: string) => (
    <View style={{ flex: 1 }}>
      <Field
        label={label}
        value={form[key]}
        onChangeText={(v) => setForm({ ...form, [key]: v.replace(/[^\d.,]/g, '') })}
        keyboardType="decimal-pad"
        inputMode="decimal"
        maxLength={6}
      />
    </View>
  );
  return (
    <Sheet open={open} onClose={onClose} title="Add food">
      <Field
        label="What was it? (optional)"
        placeholder="Chicken and rice"
        value={form.name}
        onChangeText={(name) => setForm({ ...form, name })}
        autoCapitalize="sentences"
        maxLength={80}
      />
      <View style={{ flexDirection: 'row', gap: 10 }}>
        {number('kcal', 'Calories')}
        {number('protein', 'Protein (g)')}
      </View>
      <View style={{ flexDirection: 'row', gap: 10 }}>
        {number('carbs', 'Carbs (g)')}
        {number('fat', 'Fat (g)')}
      </View>
      <T kind="small" muted>
        {add.error?.message ??
          'Fill in what you know. Calories are worked out from the rest if you leave them empty.'}
      </T>
      <Button
        title="Add to today"
        busy={add.isPending}
        disabled={!form.kcal && !form.protein && !form.carbs && !form.fat}
        onPress={() => add.mutate()}
      />
    </Sheet>
  );
}

function Recipes() {
  const s = useStyles(make);
  const theme = useTheme();
  const { c, dark } = theme;
  const router = useRouter();
  const [meal, setMeal] = useState('');
  const [tag, setTag] = useState('');
  const { data, error, refetch } = useQuery({
    queryKey: ['recipes'],
    staleTime: 60 * 60 * 1000,
    queryFn: () => api<RecipeList>('/recipes'),
  });
  if (!data) return <Waiting error={error} retry={refetch} />;
  const shown = data.items.filter(
    (r: Recipe) => (!meal || r.meal === meal) && (!tag || r.tags.includes(tag)),
  );
  return (
    <>
      <View style={{ gap: 8 }}>
        <Row>
          <Chip label="All" on={!meal} onPress={() => setMeal('')} />
          {data.meals.map((m) => (
            <Chip
              key={m.key}
              label={m.label}
              dot={tint(m.color, dark)}
              on={meal === m.key}
              onPress={() => setMeal(meal === m.key ? '' : m.key)}
            />
          ))}
        </Row>
        <Row>
          {data.tags.map((t) => (
            <Chip
              key={t.key}
              label={t.label}
              on={tag === t.key}
              onPress={() => setTag(tag === t.key ? '' : t.key)}
            />
          ))}
        </Row>
      </View>
      {shown.length ? (
        <View style={{ gap: 8 }}>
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
                  {r.protein}
                </T>
                <T kind="label" style={{ fontSize: 11, lineHeight: 14 }}>
                  g protein
                </T>
              </View>
              <View style={{ flex: 1, gap: 2 }}>
                <T kind="strong" numberOfLines={2}>
                  {r.name}
                </T>
                <T kind="small" muted>
                  {r.minutes} min · {thousands(r.kcal)} kcal
                </T>
              </View>
              <Icon name="chevron-right" size={13} color={c.muted} />
            </Pressable>
          ))}
        </View>
      ) : (
        <Empty title="No recipe for that yet" text="Try another meal or turn off a filter." />
      )}
    </>
  );
}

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
    minHeight: 40,
    marginBottom: -8,
    borderTopWidth: 1,
    borderTopColor: c.border,
    paddingTop: 6,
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
