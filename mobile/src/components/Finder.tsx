import { useDeferredValue, useEffect, useMemo, useRef, useState } from 'react';
import { Pressable, ScrollView, ScrollViewInstance, View, ViewStyle } from 'react-native';

import { GROUPS } from '@/art/mixer';
import { ANY, type Filter, filtersOn, find, SORTS } from '@/lib/catalog';
import { ENVS, LEVELS } from '@/lib/prefs';
import { useCatalog } from '@/lib/saved';
import { Colors, gutter, radius, tint, useStyles, useTheme } from '@/lib/theme';

import { Icon } from './Icon';
import { SearchBox } from './SearchBox';
import { Button, Chip, Sheet, T } from './ui';

/** Searching and filtering the whole library, on the phone: no waiting, no signal needed. */
export function useFinder(start: Partial<Filter> = {}) {
  const [typed, setTyped] = useState('');
  const [filter, setFilter] = useState<Filter>({ ...ANY, ...start });
  const catalog = useCatalog();
  const q = useDeferredValue(typed.trim());
  const items = useMemo(
    () => (catalog.data ? find(catalog.data, { q, ...filter }) : []),
    [catalog.data, q, filter],
  );
  return {
    ...{ typed, setTyped, filter, catalog, items },
    change: (next: Partial<Filter>) => setFilter((old) => ({ ...old, ...next })),
    /** Nothing typed and nothing picked. */
    plain: !q && !filter.groups.length && !filtersOn(filter),
  };
}
export type Finder = ReturnType<typeof useFinder>;

/** The search box with the filter button beside it, and under them what's on: the filters
    (tap one to drop it) and the muscles to pick from. */
export function FinderBar({ finder, muscles }: { finder: Finder; muscles: boolean }) {
  const { dark } = useTheme();
  const { filter, change, catalog } = finder;
  const [open, setOpen] = useState(false);
  const chips = useRef<ScrollViewInstance>(null);
  useEffect(() => chips.current?.scrollTo({ x: 0 }), [filter]);
  const on = filtersOn(filter);
  const dropped = (label: string | undefined, next: Partial<Filter>) =>
    label ? (
      <Chip
        key={label}
        label={label}
        icon="x-lg"
        hint={`Remove filter ${label}`}
        on
        onPress={() => change(next)}
      />
    ) : null;
  const toggle = (key: string) => {
    const has = filter.groups.includes(key);
    change({ groups: has ? filter.groups.filter((g) => g !== key) : [...filter.groups, key] });
  };
  // The picked ones first, so they're never out of sight.
  const groups = [...GROUPS].sort(
    (a, b) => Number(filter.groups.includes(b.key)) - Number(filter.groups.includes(a.key)),
  );
  return (
    <View>
      <View style={{ flexDirection: 'row', gap: 8, paddingHorizontal: gutter }}>
        <View style={{ flex: 1 }}>
          <SearchBox value={finder.typed} onChange={finder.setTyped} />
        </View>
        <FilterButton on={on} onPress={() => setOpen(true)} />
      </View>
      {muscles || on ? (
        <ScrollView
          ref={chips}
          horizontal
          showsHorizontalScrollIndicator={false}
          keyboardShouldPersistTaps="handled"
          style={{ flexGrow: 0, flexShrink: 0 }}
          contentContainerStyle={{ gap: 8, paddingHorizontal: gutter, paddingVertical: 12 }}
        >
          {dropped(catalog.data?.equipment.find((x) => x.key === filter.eq)?.label, { eq: '' })}
          {dropped(filter.level, { level: '' })}
          {dropped(ENVS.find(([k]) => k === filter.env)?.[1], { env: '' })}
          {dropped(SORTS.find(([k]) => k === filter.sort && k !== 'popular')?.[1], {
            sort: 'popular',
          })}
          {groups.map((g) => (
            <Chip
              key={g.key}
              label={g.label}
              dot={tint(g.color, dark)}
              on={filter.groups.includes(g.key)}
              onPress={() => toggle(g.key)}
            />
          ))}
        </ScrollView>
      ) : (
        <View style={{ height: 12 }} />
      )}

      <Sheet
        open={open}
        onClose={() => setOpen(false)}
        title="Filters"
        footer={
          <View style={{ flexDirection: 'row', gap: 8 }}>
            <Button
              title="Clear all"
              kind="line"
              disabled={!on && !filter.groups.length}
              onPress={() => change(ANY)}
            />
            <Button
              title={`Show ${finder.items.length}`}
              label={`Show ${finder.items.length} exercises`}
              style={{ flex: 1 }}
              onPress={() => setOpen(false)}
            />
          </View>
        }
      >
        <Choice
          title="Equipment"
          options={[['', 'Any'], ...(catalog.data?.equipment ?? []).map(pair)]}
          value={filter.eq}
          onChange={(eq) => change({ eq })}
        />
        <Choice
          title="Level"
          options={[['', 'Any'], ...LEVELS.map(([, label]): [string, string] => [label, label])]}
          value={filter.level}
          onChange={(level) => change({ level })}
        />
        <Choice
          title="Training at"
          options={[['', 'Anywhere'], ...ENVS]}
          value={filter.env}
          onChange={(env) => change({ env })}
        />
        <Choice
          title="Sort"
          options={SORTS}
          value={filter.sort}
          onChange={(sort) => change({ sort })}
        />
      </Sheet>
    </View>
  );
}

const pair = (x: { key: string; label: string }): [string, string] => [x.key, x.label];

/** The button beside a search box; says how many filters are on. */
export function FilterButton({ on, onPress }: { on: number; onPress: () => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={on ? `Filters, ${on} on` : 'Filters'}
      onPress={onPress}
      style={({ pressed }) => [
        s.button,
        on ? { backgroundColor: c.ink, borderColor: c.ink } : null,
        pressed && { opacity: 0.7 },
      ]}
    >
      <Icon name="sliders" size={18} color={on ? c.onInk : c.text} />
      {on ? (
        <T kind="label" color={c.onInk}>
          {on}
        </T>
      ) : null}
    </Pressable>
  );
}

/** One question of a filter sheet, its answers as chips. */
export function Choice<K extends string>(props: {
  title: string;
  options: readonly (readonly [K, string])[];
  value: K;
  onChange: (key: K) => void;
}) {
  return (
    <View style={{ gap: 8 }}>
      <T kind="label">{props.title}</T>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {props.options.map(([key, label]) => (
          <Chip
            key={key}
            label={label}
            on={key === props.value}
            onPress={() => props.onChange(key)}
          />
        ))}
      </View>
    </View>
  );
}

const make = (c: Colors) => ({
  button: {
    minWidth: 52,
    minHeight: 50,
    paddingHorizontal: 12,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 7,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.borderStrong,
    backgroundColor: c.surface,
  } as ViewStyle,
});
