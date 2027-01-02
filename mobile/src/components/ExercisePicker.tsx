import { useMemo, useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  SectionList,
  View,
  ViewStyle,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { ANY } from '@/lib/catalog';
import { usePrefs } from '@/lib/prefs';
import { useSaved } from '@/lib/saved';
import { Colors, gutter, radius, useStyles, useTheme } from '@/lib/theme';
import type { CatalogEntry } from '@/lib/types';
import { buzz } from '@/lib/workout';

import { Thumb } from './BodyFigure';
import { PickerBar, useFinder } from './Finder';
import { Icon } from './Icon';
import { Modal } from './Modal';
import { NoSwipe } from './SwipeBack';
import { Button, Empty, Footer, IconButton, T, Waiting } from './ui';

type Props = {
  open: boolean;
  onClose: () => void;
  title: string;
  /** What's in the workout already. */
  here: string[];
  /** Where it's done, when that isn't where they usually train. */
  env?: string;
  /** The first tap is the answer (a swap), instead of ticking several. */
  single?: boolean;
  onPick: (picks: CatalogEntry[]) => void;
};

/** Every exercise, to add to a workout or swap in. The list is on the phone, so it answers
    as fast as someone types and works with no signal. */
export function ExercisePicker(props: Props) {
  return (
    <Modal
      visible={props.open}
      animationType="slide"
      onRequestClose={props.onClose}
      statusBarTranslucent
    >
      <NoSwipe>
        <Inside {...props} />
      </NoSwipe>
    </Modal>
  );
}

function Inside({ onClose, title, here, env: asked, single, onPick }: Props) {
  const s = useStyles(make);
  const { c } = useTheme();
  const edge = useSafeAreaInsets();
  const prefs = usePrefs();
  const env = asked ?? prefs.env;
  const finder = useFinder({ env: env === 'gym' ? '' : env }); // a gym has everything
  const [picked, setPicked] = useState<CatalogEntry[]>([]);
  const { catalog, items, typed, filter } = finder;
  const saved = useSaved().data;

  const sections = useMemo(() => {
    const asked = typed || filter.groups.length || filter.sort !== 'popular';
    if (asked || !saved) return items.length ? [{ title: '', data: items }] : [];
    const by = new Map(items.map((x) => [x.slug, x]));
    const take = (slugs: string[]) =>
      slugs.flatMap((slug) => {
        const x = by.get(slug);
        return x && by.delete(slug) ? [x] : [];
      });
    const recent = take(saved.recent);
    const hearts = take(saved.exercises.map((x) => x.slug));
    return [
      { title: 'Logged lately', data: recent },
      { title: 'Favorites', data: hearts },
      { title: recent.length || hearts.length ? 'All exercises' : '', data: [...by.values()] },
    ].filter((x) => x.data.length);
  }, [items, saved, typed, filter]);

  const tap = (x: CatalogEntry) => {
    if (single) return onPick([x]);
    buzz('tick');
    setPicked((old) => (old.includes(x) ? old.filter((o) => o !== x) : [...old, x]));
  };

  const row = ({ item }: { item: CatalogEntry }) => {
    const on = picked.includes(item);
    return (
      <Pressable
        accessibilityRole={single ? 'button' : 'checkbox'}
        accessibilityState={single ? undefined : { checked: on }}
        onPress={() => tap(item)}
        style={({ pressed }) => [s.row, on && s.on, pressed && { opacity: 0.7 }]}
      >
        <Thumb works={item.works} color={item.group?.color ?? c.muted} size={48} />
        <View style={{ flex: 1, gap: 2 }}>
          <T kind="strong" numberOfLines={2}>
            {item.name}
          </T>
          <T kind="small" muted numberOfLines={1}>
            {here.includes(item.slug)
              ? 'In this workout'
              : [item.group?.label, item.equipment].filter(Boolean).join(' · ')}
          </T>
        </View>
        {single ? null : (
          <View style={[s.mark, on && { backgroundColor: c.gold, borderColor: c.gold }]}>
            {on ? <Icon name="check-lg" size={14} color={c.onGold} /> : null}
          </View>
        )}
      </Pressable>
    );
  };

  return (
    <KeyboardAvoidingView
      style={{ flex: 1, backgroundColor: c.bg, paddingTop: edge.top + 4 }}
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
    >
      <View style={{ paddingHorizontal: gutter, paddingBottom: 8 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center' }}>
          <T kind="heading" accessibilityRole="header" style={{ flex: 1 }} numberOfLines={1}>
            {title}
          </T>
          <IconButton icon="x-lg" label="Close" size={16} onPress={onClose} />
        </View>
      </View>
      <PickerBar finder={finder} />
      <SectionList
        sections={sections}
        keyExtractor={(x) => x.slug}
        renderItem={row}
        renderSectionHeader={({ section }) =>
          section.title ? (
            <T kind="label" muted style={{ paddingTop: 10, paddingBottom: 8 }}>
              {section.title}
            </T>
          ) : null
        }
        stickySectionHeadersEnabled={false}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode="on-drag"
        contentContainerStyle={{ paddingHorizontal: gutter, paddingBottom: edge.bottom + 24 }}
        ListEmptyComponent={
          catalog.data ? (
            <Empty title="Nothing found" text="Try fewer words or filters, or another muscle.">
              {finder.plain ? null : (
                <Button
                  title="Clear search and filters"
                  kind="line"
                  small
                  onPress={() => {
                    finder.setTyped('');
                    finder.change(ANY);
                  }}
                />
              )}
            </Empty>
          ) : (
            <Waiting error={catalog.error} retry={catalog.refetch} />
          )
        }
      />
      {picked.length ? (
        <Footer>
          <Button
            title={picked.length === 1 ? `Add ${picked[0].name}` : `Add ${picked.length} exercises`}
            icon="plus-lg"
            onPress={() => onPick(picked)}
          />
        </Footer>
      ) : null}
    </KeyboardAvoidingView>
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 9,
    paddingRight: 14,
    marginBottom: 8,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  on: { borderColor: c.gold, backgroundColor: c.goldSoft } as ViewStyle,
  mark: {
    width: 26,
    height: 26,
    borderRadius: 13,
    borderWidth: 1.5,
    borderColor: c.borderStrong,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
});
