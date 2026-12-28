import { useDeferredValue, useEffect, useMemo, useRef, useState } from 'react';
import { ScrollView, ScrollViewInstance, View } from 'react-native';

import { GROUPS } from '@/art/mixer';
import { ANY, type Filter, filtersOn, find, SORTS } from '@/lib/catalog';
import { ENVS, LEVELS } from '@/lib/prefs';
import { useCatalog } from '@/lib/saved';
import { gutter, tint, useTheme } from '@/lib/theme';

import { FilterButton } from './FilterButton';
import { SearchBox } from './SearchBox';
import { OwnSwipe } from './SwipeBack';
import { Button, Chip, Sheet, T } from './ui';

/** Searching and filtering the whole library, on the phone: no waiting, no signal needed. */
export function useFinder(start: Partial<Filter> = {}, words = '') {
  const [typed, setTyped] = useState(words);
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

/** One line of filters like the website's: every filter, then the three asked for most. A
    chip says what's picked, and opens just its own question. */
export function FilterChips(props: {
  finder: Finder;
  /** Told what was picked, for a page that shows the answer somewhere else. */
  onPicked?: (filter: Filter) => void;
}) {
  const { filter, change, catalog } = props.finder;
  const [which, setWhich] = useState<Ask>('all');
  const [open, setOpen] = useState(false);
  const ask = (next: Ask) => {
    setWhich(next);
    setOpen(true);
  };
  const on = filtersOn(filter) + filter.groups.length;
  const muscles = GROUPS.filter((g) => filter.groups.includes(g.key));
  const kit = catalog.data?.equipment.find((x) => x.key === filter.eq)?.label;
  const chip = (what: Ask, label: string, lit: boolean) => (
    <Chip label={label} icon="chevron-down" on={lit} onPress={() => ask(what)} />
  );
  return (
    <>
      <OwnSwipe>
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          keyboardShouldPersistTaps="handled"
          style={{ flexGrow: 0, flexShrink: 0 }}
          contentContainerStyle={{ gap: 8, paddingHorizontal: gutter, paddingVertical: 10 }}
        >
          <Chip
            lead="sliders"
            label={on ? String(on) : undefined}
            hint={on ? `All filters, ${on} on` : 'All filters'}
            on={!!on}
            onPress={() => ask('all')}
          />
          {chip(
            'muscles',
            muscles.length > 1 ? `${muscles.length} muscles` : (muscles[0]?.label ?? 'Muscles'),
            !!muscles.length,
          )}
          {chip('eq', kit ?? 'Equipment', !!kit)}
          {chip('level', filter.level || 'Level', !!filter.level)}
          {on ? <Chip label="Clear" icon="x-lg" onPress={() => change(ANY)} /> : null}
        </ScrollView>
      </OwnSwipe>
      <FilterSheet
        finder={props.finder}
        which={which}
        open={open}
        onClose={() => setOpen(false)}
        onPicked={props.onPicked}
      />
    </>
  );
}

/** The search box with the filter button beside it, and under them what's on (tap one to
    drop it) and the muscles to pick from: for picking exercises, where a muscle is one tap. */
export function PickerBar({ finder }: { finder: Finder }) {
  const { dark } = useTheme();
  const { filter, change, catalog } = finder;
  const [open, setOpen] = useState(false);
  const chips = useRef<ScrollViewInstance>(null);
  useEffect(() => chips.current?.scrollTo({ x: 0 }), [filter]);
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
        <FilterButton on={filtersOn(filter)} onPress={() => setOpen(true)} />
      </View>
      <OwnSwipe>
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
              onPress={() => change({ groups: flip(filter.groups, g.key) })}
            />
          ))}
        </ScrollView>
      </OwnSwipe>
      <FilterSheet finder={finder} which="all" open={open} onClose={() => setOpen(false)} />
    </View>
  );
}

const flip = (list: string[], key: string) =>
  list.includes(key) ? list.filter((x) => x !== key) : [...list, key];

type Ask = 'all' | 'muscles' | 'eq' | 'level';
const TITLES: Record<Ask, string> = {
  all: 'Filters',
  muscles: 'Muscles',
  eq: 'Equipment',
  level: 'Level',
};

function FilterSheet(props: {
  finder: Finder;
  which: Ask;
  open: boolean;
  onClose: () => void;
  onPicked?: (filter: Filter) => void;
}) {
  const { dark } = useTheme();
  const { which, onClose, onPicked } = props;
  const { filter, change, catalog, items } = props.finder;
  const all = which === 'all';
  const done = (picked: Filter) => {
    onClose();
    onPicked?.(picked);
  };
  /** A question of its own is answered with one tap; among the others it waits for Show. */
  const answer = (next: Partial<Filter>) => {
    change(next);
    if (!all) done({ ...filter, ...next });
  };
  return (
    <Sheet
      open={props.open}
      onClose={onClose}
      title={TITLES[which]}
      footer={
        which === 'eq' || which === 'level' ? undefined : (
          <View style={{ flexDirection: 'row', gap: 8 }}>
            <Button
              title={all ? 'Clear all' : 'Clear'}
              kind="line"
              disabled={!filter.groups.length && !(all && filtersOn(filter))}
              onPress={() => change(all ? ANY : { groups: [] })}
            />
            <Button
              title={`Show ${items.length}`}
              label={`Show ${items.length} exercises`}
              style={{ flex: 1 }}
              onPress={() => done(filter)}
            />
          </View>
        )
      }
    >
      {all || which === 'muscles' ? (
        <View style={{ gap: 8 }}>
          <T kind={all ? 'label' : 'small'} muted={!all}>
            {all ? 'Muscles' : 'Exercises that work all the muscles you pick.'}
          </T>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            {GROUPS.map((g) => (
              <Chip
                key={g.key}
                label={g.label}
                dot={tint(g.color, dark)}
                on={filter.groups.includes(g.key)}
                onPress={() => change({ groups: flip(filter.groups, g.key) })}
              />
            ))}
          </View>
        </View>
      ) : null}
      {all || which === 'eq' ? (
        <Choice
          title={all ? 'Equipment' : ''}
          options={[['', 'Any'], ...(catalog.data?.equipment ?? []).map(pair)]}
          value={filter.eq}
          onChange={(eq) => answer({ eq })}
        />
      ) : null}
      {all || which === 'level' ? (
        <Choice
          title={all ? 'Level' : ''}
          options={[['', 'Any'], ...LEVELS.map(([, label]): [string, string] => [label, label])]}
          value={filter.level}
          onChange={(level) => answer({ level })}
        />
      ) : null}
      {all ? (
        <>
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
        </>
      ) : null}
    </Sheet>
  );
}

const pair = (x: { key: string; label: string }): [string, string] => [x.key, x.label];

/** One question of a filter sheet, its answers as chips. */
export function Choice<K extends string>(props: {
  title: string;
  options: readonly (readonly [K, string])[];
  value: K;
  onChange: (key: K) => void;
}) {
  return (
    <View style={{ gap: 8 }}>
      {props.title ? <T kind="label">{props.title}</T> : null}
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
