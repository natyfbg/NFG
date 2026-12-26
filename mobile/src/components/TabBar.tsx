import { useRouter } from 'expo-router';
import type { MaterialTopTabBarProps } from 'expo-router/js-top-tabs';
import { Animated, Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';

import type { IconName } from '@/art/icons';
import { BAR as LOOK, Colors, radius, useStyles } from '@/lib/theme';
import { useWorkout } from '@/lib/workout';

import { Icon } from './Icon';
import { T } from './ui';

/** Each tab's icon: outlined, and filled in where you are. */
const ICONS: Record<string, [IconName, IconName]> = {
  index: ['house-door', 'house-door-fill'],
  exercises: ['grid', 'grid-fill'],
  programs: ['calendar-week', 'calendar-week-fill'],
  food: ['egg-fried', 'egg-fried'],
};
const BAR = 64;
const RESUME = 50;
const GAP = 8;
const SIDE = 10; // clear of the screen's edge
const PAD = 6; // inside the bar, and between the tabs

/** How much a tab screen leaves free at its end so nothing hides behind the floating bar
    (on top of the phone's own edge, which every page leaves already). */
export function useTabBarSpace(): number {
  const { workout } = useWorkout();
  return BAR + GAP + (workout ? RESUME + GAP : 0);
}

/** Four places on a floating bar like the website's, and the workout in progress above
    them so it's one tap from anywhere. The dark tile hangs on the pages' own place
    (`position`), moved by the phone itself: it goes along with the finger, and doesn't wait
    for a page to be drawn. */
export function TabBar(props: MaterialTopTabBarProps) {
  const { state, descriptors, emitter, position, jumpTo } = props;
  const s = useStyles(make);
  const screen = useWindowDimensions().width;
  const edge = useSafeAreaInsets();
  const router = useRouter();
  const { workout } = useWorkout();
  const count = state.routes.length;
  const wide = (screen - 2 * (SIDE + 1 + PAD) - (count - 1) * PAD) / count;
  const tile = position.interpolate({
    inputRange: [0, count - 1],
    outputRange: [0, (count - 1) * (wide + PAD)],
    extrapolate: 'clamp',
  });
  return (
    <View pointerEvents="box-none" style={[s.wrap, { bottom: Math.max(edge.bottom, 12) }]}>
      {workout ? (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`Resume ${workout.title}`}
          onPress={() => router.push('/train')}
          style={[s.float, s.resume]}
        >
          <Icon name="stopwatch" size={18} color={LOOK.mark} />
          <T kind="strong" color={LOOK.onTile} numberOfLines={1} style={{ flex: 1 }}>
            {workout.title}
          </T>
          <T kind="label" color={LOOK.onTile}>
            {workout.progress.done} of {workout.progress.total} sets
          </T>
          <Icon name="chevron-right" size={14} color={LOOK.onTile} />
        </Pressable>
      ) : null}
      <View style={[s.float, s.bar]} accessibilityRole="tablist">
        {/* The gold has a box of its own: on a phone (not in a browser) "100%" leaves out the
            bar's padding, and the gold stopped short of the edge. */}
        <View style={s.back} pointerEvents="none">
          <Svg width="100%" height="100%">
            <Defs>
              <LinearGradient id="bar" x1="0" y1="0" x2="0" y2="1">
                <Stop offset="0" stopColor={LOOK.top} />
                <Stop offset="1" stopColor={LOOK.gold} />
              </LinearGradient>
            </Defs>
            <Rect width="100%" height="100%" rx={radius.lg + 1} fill="url(#bar)" />
          </Svg>
        </View>
        <Animated.View
          pointerEvents="none"
          style={[s.tile, { width: wide, transform: [{ translateX: tile }] }]}
        >
          <View style={s.mark} />
        </Animated.View>
        {state.routes.map((route, i) => {
          const on = state.index === i;
          const { title } = descriptors[route.key].options;
          const face = (filled: boolean) => (
            <>
              <Icon
                name={ICONS[route.name][filled ? 1 : 0]}
                size={20}
                color={filled ? LOOK.onTile : LOOK.ink}
              />
              <T
                kind="label"
                color={filled ? LOOK.onTile : LOOK.ink}
                style={s.name}
                numberOfLines={1}
              >
                {title}
              </T>
            </>
          );
          const lit = position.interpolate({
            inputRange: [i - 1, i, i + 1],
            outputRange: [0, 1, 0],
            extrapolate: 'clamp',
          });
          const dim = position.interpolate({
            inputRange: [i - 1, i, i + 1],
            outputRange: [1, 0, 1],
            extrapolate: 'clamp',
          });
          const press = () => {
            const event = emitter.emit({
              type: 'tabPress',
              target: route.key,
              canPreventDefault: true,
            });
            if (!on && !event.defaultPrevented) jumpTo(route.key);
          };
          return (
            <Pressable
              // Not route.key: that changes when a tab loads, and a tap under way would be lost.
              key={route.name}
              accessibilityRole="tab"
              accessibilityLabel={title}
              accessibilityState={{ selected: on }}
              onPress={press}
              style={({ pressed }) => [s.tab, pressed && !on && s.pressed]}
            >
              <Animated.View style={[s.face, { opacity: dim }]}>{face(false)}</Animated.View>
              <Animated.View style={[s.face, { opacity: lit }]}>{face(true)}</Animated.View>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const make = (_: Colors) => ({
  wrap: { position: 'absolute', left: SIDE, right: SIDE, gap: GAP } as ViewStyle,
  float: {
    borderRadius: radius.lg + 2,
    boxShadow: '0 8px 24px rgba(0,0,0,.26)',
  } as ViewStyle,
  resume: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    height: RESUME,
    paddingHorizontal: 16,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,.16)',
    backgroundColor: LOOK.tile,
  } as ViewStyle,
  bar: {
    flexDirection: 'row',
    gap: PAD,
    height: BAR,
    padding: PAD,
    borderWidth: 1,
    borderColor: LOOK.edge,
    backgroundColor: LOOK.gold,
  } as ViewStyle,
  back: { position: 'absolute', left: 0, top: 0, right: 0, bottom: 0 } as ViewStyle,
  tile: {
    position: 'absolute',
    left: PAD,
    top: PAD,
    bottom: PAD,
    alignItems: 'center',
    borderRadius: 14,
    backgroundColor: LOOK.tile,
  } as ViewStyle,
  tab: { flex: 1, borderRadius: 14 } as ViewStyle,
  face: {
    ...{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0 },
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
  } as ViewStyle,
  pressed: { backgroundColor: 'rgba(23,23,20,.12)' } as ViewStyle,
  mark: {
    position: 'absolute',
    top: 3,
    width: 18,
    height: 3,
    borderRadius: 2,
    backgroundColor: LOOK.mark,
  } as ViewStyle,
  name: { fontSize: 12, lineHeight: 16 },
});
