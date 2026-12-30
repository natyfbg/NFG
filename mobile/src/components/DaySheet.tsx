import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { ReactNode, useState } from 'react';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';

import { api } from '@/lib/api';
import { picks } from '@/lib/draft';
import type { Sessions } from '@/lib/next';
import { useSaved } from '@/lib/saved';
import { Colors, radius, useStyles, useTheme, wash } from '@/lib/theme';
import type { OwnDay } from '@/lib/types';
import { buzz } from '@/lib/workout';

import { Icon } from './Icon';
import { SessionTile } from './SessionTile';
import { Button, IconButton, Sheet, T } from './ui';

type Props = {
  /** The weekday it's about ("Saturday"); null when it's closed. */
  name: string | null;
  /** What's on it now. */
  day: OwnDay | null;
  level: string;
  env: string;
  onClose: () => void;
  /** This day becomes something else: "session:push", "saved:<id>", "" for rest. */
  onPick: (token: string, stay?: boolean) => void;
  /** Exercises from the list: added to what's there, or (`fresh`) instead of it. */
  onExercises: (fresh: boolean) => void;
  onMix: () => void;
};

/** What's on a day of their own program: ours, theirs, a mix, their pick, or rest. */
export function DaySheet(props: Props) {
  const { name, day, level, env, onClose, onPick, onExercises, onMix } = props;
  // It keeps what it said while it slides away.
  const [shown, setShown] = useState(name);
  if (name && name !== shown) setShown(name);
  const [open, setOpen] = useState(false);
  const { width } = useWindowDimensions();
  const saved = useSaved().data?.workouts.filter((w) => w.items.length) ?? [];
  const sessions = useQuery({
    queryKey: ['sessions', level, env],
    queryFn: () => api<Sessions>('/sessions', { query: { level, env } }),
    placeholderData: keepPreviousData,
    enabled: !!name,
  });
  const pick = (token: string) => {
    buzz('tick');
    onPick(token);
  };
  return (
    <Sheet open={!!name} onClose={onClose} title={`What’s on ${shown}?`}>
      <View style={{ gap: 14 }}>
        {day ? (
          <>
            <Contents
              day={day}
              onTakeOut={(slug) =>
                onPick(
                  picks(
                    day,
                    day.items.map((x) => x.slug).filter((x) => x !== slug),
                  ),
                  true,
                )
              }
              onAdd={() => onExercises(false)}
            />
            <T kind="strong">Or something else</T>
          </>
        ) : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 9 }}>
          {sessions.data?.items.map((card) => (
            <SessionTile
              key={card.key}
              card={card}
              size={width < 360 ? 64 : 80}
              height={78}
              text={`${card.exercises} exercises`}
              onPress={() => pick(`session:${card.key}`)}
            />
          ))}
        </View>
        <View>
          <Choice
            title="Your workouts"
            text={saved.length ? `${saved.length} saved` : 'None saved yet'}
            open={open}
            onPress={() => setOpen(!open)}
          />
          {open
            ? saved.map((w) => (
                <Choice
                  key={w.id}
                  inside
                  title={w.title}
                  text={`${w.items.length} ${w.items.length === 1 ? 'exercise' : 'exercises'} · ${w.minutes} min`}
                  onPress={() => pick(`saved:${w.id}`)}
                />
              ))
            : null}
          {open && !saved.length ? (
            <T kind="small" muted style={{ paddingVertical: 10 }}>
              Save a session, a mix or a workout you finished, and it’s here.
            </T>
          ) : null}
          <Choice title="Mix muscles" text="Tap the body, get a workout" onPress={onMix} />
          <Choice
            title="Pick exercises yourself"
            text="Start with an empty day"
            onPress={() => onExercises(true)}
          />
          <Choice title="Rest" text="Nothing planned" last onPress={() => pick('')} />
        </View>
      </View>
    </Sheet>
  );
}

function Contents(props: { day: OwnDay; onTakeOut: (slug: string) => void; onAdd: () => void }) {
  const s = useStyles(make);
  const theme = useTheme();
  const { day, onTakeOut, onAdd } = props;
  const n = day.items.length;
  return (
    <View style={[s.has, { backgroundColor: wash(day.color, theme) }]}>
      <View style={s.head}>
        <T kind="heading" style={{ flexShrink: 1 }}>
          {day.name}
        </T>
        <T kind="small" muted>
          {n} {n === 1 ? 'exercise' : 'exercises'} · {day.minutes} min
        </T>
      </View>
      {day.items.map((x) => (
        <View key={x.slug} style={s.item}>
          <T kind="strong" style={{ flex: 1, fontSize: 15 }}>
            {x.name}
          </T>
          <IconButton
            icon="x-lg"
            label={`Take out ${x.name}`}
            size={13}
            color={theme.c.muted}
            onPress={() => onTakeOut(x.slug)}
          />
        </View>
      ))}
      <Button
        title="Add exercises"
        icon="plus-lg"
        kind="line"
        small
        onPress={onAdd}
        style={{ alignSelf: 'flex-start', marginTop: 6 }}
      />
    </View>
  );
}

function Choice(props: {
  title: string;
  text: string;
  onPress: () => void;
  open?: boolean;
  inside?: boolean;
  last?: boolean;
}): ReactNode {
  const s = useStyles(make);
  const { c } = useTheme();
  const { title, text, onPress, open, inside, last } = props;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={open === undefined ? undefined : { expanded: open }}
      onPress={onPress}
      style={({ pressed }) => [
        s.choice,
        inside && { paddingLeft: 14 },
        last && { borderBottomWidth: 0 },
        pressed && { opacity: 0.6 },
      ]}
    >
      <View style={{ flex: 1 }}>
        <T kind="strong">{title}</T>
        <T kind="small" muted>
          {text}
        </T>
      </View>
      <Icon
        name={inside ? 'plus-lg' : open ? 'chevron-down' : 'chevron-right'}
        size={14}
        color={c.muted}
      />
    </Pressable>
  );
}

const make = (c: Colors) => ({
  has: { padding: 14, paddingRight: 6, borderRadius: radius.lg } as ViewStyle,
  head: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'baseline',
    justifyContent: 'space-between',
    columnGap: 10,
    paddingRight: 8,
    paddingBottom: 4,
  } as ViewStyle,
  item: { flexDirection: 'row', alignItems: 'center', minHeight: 40 } as ViewStyle,
  choice: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 58,
    paddingVertical: 6,
    borderBottomWidth: 1,
    borderColor: c.border,
  } as ViewStyle,
});
