import { useQuery } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { ReactNode, useState } from 'react';
import { Linking, Pressable, View, ViewStyle } from 'react-native';

import { Icon } from '@/components/Icon';
import { Scanner } from '@/components/Scanner';
import { SearchBox } from '@/components/SearchBox';
import { Button, Card, Chip, Field, Page, Sheet, T, Title, Waiting } from '@/components/ui';
import { api, ApiError } from '@/lib/api';
import { typed } from '@/lib/diary';
import { everyday } from '@/lib/everyday';
import { newEntryId, useDiary } from '@/lib/food';
import { amountOf, fullName, portionOf, sizes } from '@/lib/foods';
import { thousands } from '@/lib/format';
import { Colors, radius, useStyles, useTheme } from '@/lib/theme';
import type { Food, FoodEntry } from '@/lib/types';

const BLANK = { name: '', kcal: '', protein: '', carbs: '', fat: '' };
/** Numbers in the food lists hardly change, and asking again costs everyone a turn. */
const DAY = 24 * 3600 * 1000;

/** Add something eaten: look it up by name or barcode, or type its numbers. */
export default function AddFood() {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const { add } = useDiary();
  const [text, setText] = useState('');
  const [asked, setAsked] = useState('');
  // From the Scan button on Food the camera opens at once.
  const [scanning, setScanning] = useState(useLocalSearchParams<{ scan?: string }>().scan === '1');
  const [code, setCode] = useState<{ code: string; type: string } | null>(null);
  const [food, setFood] = useState<Food | null>(null);
  const [form, setForm] = useState(BLANK);

  const found = useQuery({
    queryKey: ['foods', asked.toLowerCase()],
    enabled: !!asked,
    staleTime: DAY,
    retry: false,
    queryFn: () => api<{ foods: Food[]; brands: Food[] }>('/foods', { query: { q: asked } }),
  });
  const scanned = useQuery({
    queryKey: ['foods', 'barcode', code?.code],
    enabled: !!code,
    staleTime: DAY,
    retry: false,
    queryFn: async () => {
      const got = await api<{ food: Food }>(`/foods/barcode/${encodeURIComponent(code!.code)}`, {
        query: { type: code!.type },
      });
      return got.food;
    },
  });
  // What the camera read opens by itself; closed again, it stays in the list below.
  const [opened, setOpened] = useState('');
  if (scanned.data && code && opened !== code.code) {
    setOpened(code.code);
    setFood(scanned.data);
  }

  const done = (entry: FoodEntry) => {
    add(entry);
    router.dismissTo({ pathname: '/food', params: { tab: 'today' } });
  };
  const search = (q: string) => {
    setCode(null);
    setAsked(q.trim().length > 1 ? q.trim() : '');
  };
  const row = (x: Food) => (
    <Pressable
      key={x.id}
      accessibilityRole="button"
      onPress={() => setFood(x)}
      style={({ pressed }) => [s.row, pressed && { opacity: 0.7 }]}
    >
      <View style={{ flex: 1, gap: 2 }}>
        <T kind="strong" numberOfLines={2}>
          {x.name}
        </T>
        <T kind="small" muted numberOfLines={2}>
          {[
            fullName(x) === x.name ? '' : x.brand,
            `${thousands(x.per.kcal)} kcal, ${Math.round(x.per.protein)} g protein in 100 ${x.unit}`,
          ]
            .filter(Boolean)
            .join(' · ')}
        </T>
      </View>
      <Icon name="plus-lg" size={15} color={c.muted} />
    </Pressable>
  );
  const group = (title: string, list: Food[] | undefined) =>
    list?.length ? (
      <View key={title} style={{ gap: 8 }}>
        <T kind="heading">{title}</T>
        {list.map(row)}
      </View>
    ) : null;
  // While typing, and until (or instead of) an answer: the everyday foods on the phone. The
  // answer starts with the same ones, so nothing moves when it comes.
  const now = text.trim();
  const answered = !!asked && asked === now;
  const lists = answered ? found.data : undefined;
  const problem = (answered ? found.error : code ? scanned.error : null) as ApiError | null;
  const waiting = (answered && found.isFetching) || (!!code && scanned.isFetching);
  const none = lists && !lists.foods.length && !lists.brands.length;
  const foods = lists ? lists.foods : everyday(now);
  const looking = !!foods.length || !!lists?.brands.length || !!(code && scanned.data);

  return (
    <>
      <Page>
        <Title>Add food</Title>
        <View style={{ flexDirection: 'row', gap: 8 }}>
          <View style={{ flex: 1 }}>
            <SearchBox
              label="Search foods and brands"
              value={text}
              onChange={(v) => {
                setText(v);
                if (!v) search('');
              }}
              onSubmit={() => search(text)}
            />
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Scan a barcode"
            onPress={() => setScanning(true)}
            style={({ pressed }) => [s.scan, pressed && { opacity: 0.8 }]}
          >
            <Icon name="upc-scan" size={21} color={c.onGold} />
          </Pressable>
        </View>
        {now.length > 1 && !answered ? (
          <Button
            title={foods.length ? `Search all foods for “${now}”` : `Search “${now}”`}
            kind="line"
            small
            onPress={() => search(text)}
          />
        ) : null}

        {!waiting && (problem || none) ? (
          <Card style={{ gap: 4 }}>
            <T kind="strong" accessibilityLiveRegion="polite">
              {none
                ? `Nothing called “${asked}”`
                : problem?.offline
                  ? 'No signal to look it up'
                  : 'No numbers for that'}
            </T>
            <T kind="small" muted>
              {none
                ? 'Try fewer words, or type the numbers in below.'
                : problem?.offline
                  ? looking
                    ? 'Add one of these from your phone, or type the numbers in below.'
                    : 'Type the numbers in below: that works without it.'
                  : problem?.message}
            </T>
          </Card>
        ) : null}
        {looking ? (
          <>
            {code && scanned.data ? group('Scanned', [scanned.data]) : null}
            {group('Foods', foods)}
            {waiting ? <Waiting /> : null}
            {group('Brands', lists?.brands)}
            {waiting ? null : <Credit />}
          </>
        ) : waiting ? (
          <Waiting />
        ) : null}
        {!waiting && (!looking || problem) ? (
          <ByHand
            form={form}
            setForm={setForm}
            name={(problem?.body as { error?: { name?: string } } | undefined)?.error?.name}
            onDone={done}
          />
        ) : null}
      </Page>
      {scanning ? (
        <Scanner
          onClose={() => setScanning(false)}
          onCode={(value, type) => {
            setScanning(false);
            setText('');
            setAsked('');
            setOpened('');
            setCode({ code: value, type });
          }}
        />
      ) : null}
      {food ? <Amount food={food} onClose={() => setFood(null)} onDone={done} /> : null}
    </>
  );
}

/** How much of it: its own portions or by weight, with what that comes to. */
function Amount(props: { food: Food; onClose: () => void; onDone: (e: FoodEntry) => void }) {
  const { food, onClose, onDone } = props;
  const { c } = useTheme();
  const all = sizes(food);
  const [size, setSize] = useState(all[0]);
  const [count, setCount] = useState(all[0].start);
  const [wrong, setWrong] = useState('');
  const now = amountOf(food, size, count);
  const macros: [number | undefined, string][] = [
    [now?.protein, 'protein'],
    [now?.carbs, 'carbs'],
    [now?.fat, 'fat'],
  ];
  return (
    <Sheet
      open
      onClose={onClose}
      title={fullName(food)}
      footer={
        <View style={{ gap: 10 }}>
          <View style={{ flexDirection: 'row', alignItems: 'baseline', flexWrap: 'wrap', gap: 14 }}>
            <T kind="title">
              {now ? thousands(now.kcal) : '0'} <T muted>kcal</T>
            </T>
            {macros.map(([n, label]) => (
              <T key={label} kind="small" muted>
                <T kind="strong" color={c.text}>
                  {Math.round(n ?? 0)} g
                </T>{' '}
                {label}
              </T>
            ))}
          </View>
          <Button
            title="Add to today"
            onPress={() => {
              const entry = portionOf(food, size, count, newEntryId());
              if ('problem' in entry) setWrong(entry.problem);
              else onDone(entry);
            }}
          />
        </View>
      }
    >
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {all.map((x) => (
          <Chip
            key={x.key}
            label={x.label}
            on={x.key === size.key}
            onPress={() => {
              setSize(x);
              setCount(x.start);
              setWrong('');
            }}
          />
        ))}
      </View>
      <Field
        label="How many"
        value={count}
        onChangeText={(v) => {
          setCount(v.replace(/[^\d.,]/g, ''));
          setWrong('');
        }}
        keyboardType="decimal-pad"
        inputMode="decimal"
        maxLength={6}
        selectTextOnFocus
        error={wrong}
      />
    </Sheet>
  );
}

type Form = typeof BLANK;

function ByHand(props: {
  form: Form;
  setForm: (f: Form) => void;
  /** Known from the barcode, when only its numbers are missing. */
  name?: string;
  onDone: (e: FoodEntry) => void;
}) {
  const { form, setForm, name, onDone } = props;
  const { c } = useTheme();
  const [wrong, setWrong] = useState('');
  const save = () => {
    const entry = typed({ ...form, name: form.name || name || '' }, newEntryId());
    if ('problem' in entry) setWrong(entry.problem);
    else onDone(entry);
  };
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
    <Card style={{ gap: 12 }}>
      <T kind="heading">Or type it in</T>
      <Field
        label="What was it? (optional)"
        placeholder={name || 'Chicken and rice'}
        value={form.name}
        onChangeText={(v) => setForm({ ...form, name: v })}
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
      <T kind="small" muted={!wrong} color={wrong ? c.danger : undefined}>
        {wrong ||
          'Fill in what you know. Calories are worked out from the rest if you leave them empty.'}
      </T>
      <Button
        title="Add to today"
        disabled={!form.kcal && !form.protein && !form.carbs && !form.fat}
        onPress={save}
      />
    </Card>
  );
}

/** Both lists ask to be named; Open Food Facts' licence asks for the link. */
function Credit() {
  const { c } = useTheme();
  const link = (title: string, url: string) => (
    <T
      kind="small"
      color={c.goldText}
      accessibilityRole="link"
      onPress={() => void Linking.openURL(url)}
    >
      {title}
    </T>
  );
  return (
    <T kind="small" muted>
      Numbers from {link('USDA FoodData Central', 'https://fdc.nal.usda.gov/')} and, for barcodes,{' '}
      {link('Open Food Facts', 'https://world.openfoodfacts.org/')} (
      {link('Open Database License', 'https://opendatacommons.org/licenses/odbl/1-0/')}). If the
      label says something else, go by the label.
    </T>
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 64,
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  scan: {
    width: 52,
    minHeight: 50,
    borderRadius: radius.md,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: c.gold,
  } as ViewStyle,
});
