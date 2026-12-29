/* The four tabs side by side, moved by a finger or a tap on the bar. Our own instead of the
   usual pager: that one took every slightly slanted scroll down for a swipe, and the rows
   that scroll sideways (Coach's Picks, muscles, filters) never got theirs. Here a swipe has
   to be clearly sideways, and whatever scrolls by itself comes first. */
import { createStandardRouterNavigator, type NavigatorContentProps, TabRouter } from 'expo-router';
import { ReactNode, useEffect, useLayoutEffect, useRef } from 'react';
import { useWindowDimensions, View } from 'react-native';
import { Gesture, GestureDetector } from 'react-native-gesture-handler';
import Animated, {
  Easing,
  type SharedValue,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withTiming,
} from 'react-native-reanimated';
import { scheduleOnRN } from 'react-native-worklets';

import { useTheme } from '@/lib/theme';

import { reach, SIDEWAYS, Taken } from './SwipeBack';

const FAR = 0.3; // of the screen, or
const FLICK = 550; // this fast (points a second)
/** The other tabs load by themselves, one at a time after the first, so opening the app stays
    quick and a swipe never shows a blank one. */
const EACH = 450;

type Options = { title?: string };
type Events = { tabPress: { data: undefined; canPreventDefault: true } };
export type TabBarProps = {
  tabs: { key: string; name: string; title: string }[];
  index: number;
  /** Where the pages are, moved by the phone itself: 1.4 is between the second and third. */
  at: SharedValue<number>;
  press: (index: number) => void;
};
type Props = NavigatorContentProps<
  Options,
  Events,
  { bar: (props: TabBarProps) => ReactNode },
  { preload: (name: string) => void }
>;

/** A tab that wasn't opened yet has its name for a key (see processState below). */
const waits = (route: { key: string; name: string }) => route.key === route.name;

function Tabs({ state, descriptors, actions, emitter, preload, bar }: Props) {
  const { c } = useTheme();
  const { width } = useWindowDimensions();
  const far = reach(width, FAR) / width;
  const tiny = reach(width, 0.04) / width;
  const still = useReducedMotion();
  const { routes, index } = state;
  const last = routes.length - 1;
  const at = useSharedValue(index);
  const to = useSharedValue(index); // where they're going, or are
  const start = useSharedValue(0); // where the finger was when it became a swipe
  const caught = useSharedValue(0); // how far from `to` the pages were then
  const taken = useSharedValue(false);
  /** The tab open now, and the one the last swipe asked for until it is (-1: none). */
  const now = useRef(index);
  const asked = useRef(-1);

  // A tap (or a link) goes there at once; after a swipe the pages are on their way already,
  // and two quick ones pass the tab in between.
  useLayoutEffect(() => {
    now.current = index;
    if (asked.current === index) asked.current = -1;
    else if (asked.current < 0) {
      to.set(index);
      at.set(index);
    }
  }, [index, at, to]);

  const missing = routes.find(waits)?.name;
  useEffect(() => {
    if (!missing) return;
    const timer = setTimeout(() => preload(missing), EACH);
    return () => clearTimeout(timer);
  }, [missing, preload]);

  const go = (next: number) => {
    if (next === (asked.current < 0 ? now.current : asked.current)) return;
    asked.current = next;
    actions.navigate(routes[next].name);
  };
  const swipe = Gesture.Pan()
    .activeOffsetX([-SIDEWAYS.across, SIDEWAYS.across])
    .failOffsetY([-SIDEWAYS.down, SIDEWAYS.down])
    .maxPointers(1)
    .onTouchesMove((_, touch) => {
      if (taken.get()) touch.fail();
    })
    .onStart((e) => {
      // Caught on its way, it goes on from where it is.
      start.set(e.translationX);
      caught.set(at.get() - to.get());
    })
    .onUpdate((e) => {
      const moved = caught.get() + (start.get() - e.translationX) / width;
      const page = to.get() + Math.max(-1, Math.min(1, moved));
      // Past the first and the last tab it gives a little, so it's clear there's no more.
      at.set(page < 0 ? page * 0.2 : page > last ? last + (page - last) * 0.2 : page);
    })
    .onEnd((e) => {
      const swiped = (start.get() - e.translationX) / width;
      const moved = caught.get() + swiped;
      // Quick, and still going the way it went: that way. Else how far the pages are.
      const flick =
        Math.abs(e.velocityX) > FLICK && Math.abs(swiped) > tiny && swiped * e.velocityX < 0;
      const step = flick ? Math.sign(swiped) : Math.abs(moved) > far ? Math.sign(moved) : 0;
      const next = Math.max(0, Math.min(last, to.get() + step));
      to.set(next);
      at.set(still ? next : withTiming(next, { duration: 240, easing: Easing.out(Easing.cubic) }));
      scheduleOnRN(go, next);
    })
    .onFinalize((_, done) => {
      if (!done && at.get() !== to.get()) at.set(withTiming(to.get(), { duration: 160 }));
    });
  const style = useAnimatedStyle(() => ({ transform: [{ translateX: -at.get() * width }] }));

  const press = (next: number) => {
    const { key, name } = routes[next];
    const event = emitter.emit({ type: 'tabPress', target: key, canPreventDefault: true });
    if (event.defaultPrevented) return;
    asked.current = -1;
    if (next !== index) actions.navigate(name);
  };
  return (
    <Taken.Provider value={taken}>
      <GestureDetector gesture={swipe}>
        <View style={{ flex: 1, overflow: 'hidden', backgroundColor: c.bg }}>
          <Animated.View
            style={[{ flex: 1, flexDirection: 'row', width: width * routes.length }, style]}
          >
            {routes.map((route, i) => (
              <View
                // Not route.key: that changes when a tab loads.
                key={route.name}
                style={{ width, overflow: 'hidden' }}
                pointerEvents={i === index ? 'auto' : 'none'}
                aria-hidden={i !== index}
                accessibilityElementsHidden={i !== index}
                importantForAccessibility={i === index ? 'auto' : 'no-hide-descendants'}
              >
                {waits(route) ? null : descriptors[route.key]?.render()}
              </View>
            ))}
          </Animated.View>
        </View>
      </GestureDetector>
      {bar({
        tabs: routes.map(({ key, name }) => ({
          key,
          name,
          title: descriptors[key]?.options.title ?? name,
        })),
        index,
        at,
        press,
      })}
    </Taken.Provider>
  );
}

/** A tab that wasn't opened yet has no place in the state; it gets one here, so there are
    always four. */
export const SwipeTabs = createStandardRouterNavigator(Tabs, TabRouter, {
  createProps: ({ dispatch }) => ({
    preload: (name: string) => dispatch({ type: 'PRELOAD', payload: { name } }),
  }),
  processDescriptors: (all, state, describe) => {
    const more = { ...all };
    for (const name of state.routeNames) {
      if (!state.routes.some((r) => r.name === name))
        more[name] = describe({ key: undefined, name } as never);
    }
    return more;
  },
  processState: (state) => {
    const routes = state.routeNames.map(
      (name) => state.routes.find((r) => r.name === name) ?? { key: name, name },
    );
    const now = state.routes[state.index]?.name;
    return { ...state, routes, index: routes.findIndex((r) => r.name === now) } as typeof state;
  },
});
