/* Hold and drag, as on the website (static/js/sort.js): hold a row's button for a moment and
   the row comes along, the others make room, and near the edge of the screen the page moves
   too. A short tap is still the button's own. */
import { createContext, ReactNode, useContext, useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, useWindowDimensions, View, ViewStyle } from 'react-native';
import { Gesture, GestureDetector } from 'react-native-gesture-handler';
import Animated, {
  type SharedValue,
  useAnimatedReaction,
  useAnimatedStyle,
  useSharedValue,
  withTiming,
} from 'react-native-reanimated';
import { scheduleOnRN } from 'react-native-worklets';

import { radius, useTheme } from '@/lib/theme';
import { buzz } from '@/lib/workout';

import { PageScroll } from './ui';

const HOLD = 300;
const EDGE = 150; // this near the top or the bottom the page comes along
const OVER = 10; // how far past the list a row goes

type Props = {
  ids: string[];
  onSort: (ids: string[]) => void;
  /** Between two rows. */
  gap?: number;
  /** A row: its id, where it is in the list, and the place it has or would have now. */
  children: (id: string, index: number, place: number) => ReactNode;
};

/** New every time the order is: nothing of the last drag can be left on the rows. */
export const Sortable = (props: Props) => <List key={props.ids.join()} {...props} />;

type Drag = {
  /** The row that's held (-1: none), how far it is from its place, and how high each row is. */
  held: SharedValue<number>;
  by: SharedValue<number>;
  highs: SharedValue<number[]>;
  /** How far the page came along, and where the finger is on the screen. */
  came: SharedValue<number>;
  finger: SharedValue<number>;
  gap: number;
  lift: () => void;
  land: (from: number, to: number) => void;
};
const Row = createContext<{ drag: Drag; index: number } | null>(null);

const topOf = (highs: number[], gap: number, index: number) => {
  'worklet';
  let top = 0;
  for (let i = 0; i < index; i++) top += (highs[i] ?? 0) + gap;
  return top;
};

/** The place a row has that's `by` away from its own. */
const placeOf = (highs: number[], gap: number, from: number, by: number) => {
  'worklet';
  const middle = topOf(highs, gap, from) + by + (highs[from] ?? 0) / 2;
  let place = 0;
  for (let i = 0; i < highs.length; i++) {
    if (i !== from && middle > topOf(highs, gap, i) + (highs[i] ?? 0) / 2) place++;
  }
  return place;
};

/** How far a row can go: a little past the first and the last. */
const within = (highs: number[], gap: number, from: number, by: number) => {
  'worklet';
  const top = topOf(highs, gap, from);
  const most = topOf(highs, gap, highs.length) - gap - top - (highs[from] ?? 0);
  return Math.max(-top - OVER, Math.min(most + OVER, by));
};

function List({ ids, onSort, gap = 0, children }: Props) {
  const held = useSharedValue(-1);
  const by = useSharedValue(0);
  const came = useSharedValue(0);
  const finger = useSharedValue(0);
  const highs = useSharedValue<number[]>(ids.map(() => 0));
  const page = useContext(PageScroll);
  const { height } = useWindowDimensions();
  const timer = useRef<ReturnType<typeof setInterval>>(undefined);
  const [now, setNow] = useState<{ from: number; to: number } | null>(null);

  const stop = () => {
    clearInterval(timer.current);
    page?.lock(false);
  };
  useEffect(() => () => clearInterval(timer.current), []);

  const lift = () => {
    buzz('tick');
    page?.lock(true);
    clearInterval(timer.current);
    timer.current = setInterval(() => {
      const y = finger.get();
      const over = y < EDGE ? y - EDGE : Math.max(0, y - (height - EDGE));
      const moved = over && page ? page.by(over / 9) : 0;
      if (!moved) return;
      came.set(came.get() + moved);
      by.set(within(highs.get(), gap, held.get(), by.get() + moved));
    }, 16);
  };
  const land = (from: number, to: number) => {
    stop();
    setNow(null);
    if (from === to) return;
    const next = [...ids];
    next.splice(to, 0, ...next.splice(from, 1));
    AccessibilityInfo.announceForAccessibility(`Now ${to + 1} of ${ids.length}`);
    onSort(next);
  };
  const show = (from: number, to: number) => setNow(from < 0 ? null : { from, to });

  useAnimatedReaction(
    () => (held.get() < 0 ? -1 : placeOf(highs.get(), gap, held.get(), by.get())),
    (to, before) => {
      if (to !== before && to >= 0) scheduleOnRN(show, held.get(), to);
    },
  );

  const drag: Drag = { held, by, highs, came, finger, gap, lift, land };
  const placed = (i: number) => {
    if (!now) return i;
    if (i === now.from) return now.to;
    return i > now.from && i <= now.to ? i - 1 : i < now.from && i >= now.to ? i + 1 : i;
  };
  return (
    <View style={{ gap }}>
      {ids.map((id, i) => (
        <Item key={id} drag={drag} index={i}>
          {children(id, i, placed(i))}
        </Item>
      ))}
    </View>
  );
}

function Item({ drag, index, children }: { drag: Drag; index: number; children: ReactNode }) {
  const { c } = useTheme();
  const { held, by, highs, gap } = drag;
  const style = useAnimatedStyle(() => {
    const from = held.get();
    if (from < 0) return { zIndex: 0, transform: [{ translateY: 0 }] };
    if (from === index) return { zIndex: 5, transform: [{ translateY: by.get() }] };
    const to = placeOf(highs.get(), gap, from, by.get());
    const way = index > from && index <= to ? -1 : index < from && index >= to ? 1 : 0;
    const far = way * ((highs.get()[from] ?? 0) + gap);
    return { zIndex: 0, transform: [{ translateY: withTiming(far, { duration: 170 }) }] };
  });
  // The ring and the shade of the one that's held.
  const ring = useAnimatedStyle(() => ({ opacity: held.get() === index ? 1 : 0 }));
  return (
    <Row.Provider value={{ drag, index }}>
      <Animated.View
        style={style}
        onLayout={(e) => {
          const high = e.nativeEvent.layout.height;
          highs.set((old) => old.map((h, i) => (i === index ? high : h)));
        }}
      >
        <Animated.View
          pointerEvents="none"
          style={[
            {
              ...{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 },
              borderRadius: radius.md,
              backgroundColor: c.surface,
              boxShadow: '0 10px 26px rgba(0, 0, 0, 0.25)',
            },
            ring,
          ]}
        />
        {children}
        <Animated.View
          pointerEvents="none"
          style={[
            {
              ...{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 },
              borderRadius: radius.md,
              borderWidth: 2,
              borderColor: c.gold,
            },
            ring,
          ]}
        />
      </Animated.View>
    </Row.Provider>
  );
}

/** What's held to drag its row: the button in it, or the row itself. */
export function Hold({ children, style }: { children: ReactNode; style?: ViewStyle }) {
  const row = useContext(Row);
  if (!row) return children;
  return (
    <Held {...row} style={style}>
      {children}
    </Held>
  );
}

function Held(props: { drag: Drag; index: number; style?: ViewStyle; children: ReactNode }) {
  const { drag, index } = props;
  const { held, by, highs, came, finger, gap, lift, land } = drag;
  const pan = Gesture.Pan()
    .activateAfterLongPress(HOLD)
    .maxPointers(1)
    .onStart((e) => {
      if (held.get() >= 0) return;
      came.set(0);
      by.set(0);
      finger.set(e.absoluteY);
      held.set(index);
      scheduleOnRN(lift);
    })
    .onUpdate((e) => {
      if (held.get() !== index) return;
      finger.set(e.absoluteY);
      by.set(within(highs.get(), gap, index, e.translationY + came.get()));
    })
    .onFinalize((_, done) => {
      if (held.get() !== index) return;
      const all = highs.get();
      const to = done ? placeOf(all, gap, index, by.get()) : index;
      // Its new top, among the others.
      let far = 0;
      for (let i = index + 1; i <= to; i++) far += (all[i] ?? 0) + gap;
      for (let i = to; i < index; i++) far -= (all[i] ?? 0) + gap;
      by.set(
        withTiming(far, { duration: 150 }, () => {
          if (to === index) held.set(-1);
          scheduleOnRN(land, index, to);
        }),
      );
    });
  return (
    <GestureDetector gesture={pan}>
      <View collapsable={false} style={props.style}>
        {props.children}
      </View>
    </GestureDetector>
  );
}
