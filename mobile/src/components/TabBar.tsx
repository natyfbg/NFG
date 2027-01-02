import { useRouter } from 'expo-router';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';
import Animated, { interpolate, type SharedValue, useAnimatedStyle } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';

import type { IconName } from '@/art/icons';
import { BAR as LOOK, BAR_GOLD, Colors, radius, useStyles, useTheme } from '@/lib/theme';
import { useWorkout } from '@/lib/workout';

import { Icon } from './Icon';
import type { TabBarProps } from './SwipeTabs';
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
    them so it's one tap from anywhere. The dark tile hangs on the pages' own place (`at`),
    moved by the phone itself: it goes along with the finger, and doesn't wait for a page to
    be drawn. */
export function TabBar({ tabs, index, at, press }: TabBarProps) {
  const s = useStyles(make);
  const screen = useWindowDimensions().width;
  const edge = useSafeAreaInsets();
  const router = useRouter();
  const { workout } = useWorkout();
  const gold = BAR_GOLD[useTheme().dark ? 'dark' : 'light'];
  const count = tabs.length;
  const wide = (screen - 2 * (SIDE + 1 + PAD) - (count - 1) * PAD) / count;
  const tile = useAnimatedStyle(() => ({
    transform: [{ translateX: Math.max(0, Math.min(count - 1, at.get())) * (wide + PAD) }],
  }));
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
      <View
        style={[s.float, s.bar, { borderColor: gold.edge, backgroundColor: gold.gold }]}
        accessibilityRole="tablist"
      >
        {/* The gold has a box of its own: on a phone (not in a browser) "100%" leaves out the
            bar's padding, and the gold stopped short of the edge. */}
        <View style={s.back} pointerEvents="none">
          <Svg width="100%" height="100%">
            <Defs>
              <LinearGradient id="bar" x1="0" y1="0" x2="0" y2="1">
                <Stop offset="0" stopColor={gold.top} />
                <Stop offset="1" stopColor={gold.gold} />
              </LinearGradient>
            </Defs>
            <Rect width="100%" height="100%" rx={radius.lg + 1} fill="url(#bar)" />
          </Svg>
        </View>
        <Animated.View pointerEvents="none" style={[s.tile, { width: wide }, tile]}>
          <View style={s.mark} />
        </Animated.View>
        {tabs.map(({ name, title }, i) => (
          <Pressable
            key={name}
            accessibilityRole="tab"
            accessibilityLabel={title}
            accessibilityState={{ selected: index === i }}
            onPress={() => press(i)}
            style={({ pressed }) => [s.tab, pressed && index !== i && s.pressed]}
          >
            <Face name={name} title={title} at={at} place={i} />
            <Face name={name} title={title} at={at} place={i} lit />
          </Pressable>
        ))}
      </View>
    </View>
  );
}

/** The icon and the word, once as they are and once on the dark tile: one fades into the
    other as the tile comes by. */
function Face(props: {
  name: string;
  title: string;
  at: SharedValue<number>;
  place: number;
  lit?: boolean;
}) {
  const s = useStyles(make);
  const { at, place, lit } = props;
  const color = lit ? LOOK.onTile : LOOK.ink;
  const fade = useAnimatedStyle(() => {
    const on = interpolate(Math.abs(at.get() - place), [0, 1], [1, 0], 'clamp');
    return { opacity: lit ? on : 1 - on };
  });
  return (
    <Animated.View style={[s.face, fade]}>
      <Icon name={ICONS[props.name][lit ? 1 : 0]} size={20} color={color} />
      <T kind="label" color={color} style={s.name} numberOfLines={1}>
        {props.title}
      </T>
    </Animated.View>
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
