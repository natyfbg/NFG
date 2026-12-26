import { useRouter } from 'expo-router';
import type { MaterialTopTabBarProps } from 'expo-router/js-top-tabs';
import { Pressable, View, ViewStyle } from 'react-native';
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

/** How much a tab screen leaves free at its end so nothing hides behind the floating bar
    (on top of the phone's own edge, which every page leaves already). */
export function useTabBarSpace(): number {
  const { workout } = useWorkout();
  return BAR + GAP + (workout ? RESUME + GAP : 0);
}

/** Four places on a floating bar like the website's, and the workout in progress above
    them so it's one tap from anywhere. */
export function TabBar({ state, descriptors, emitter, navigateToTab }: MaterialTopTabBarProps) {
  const s = useStyles(make);
  const edge = useSafeAreaInsets();
  const router = useRouter();
  const { workout } = useWorkout();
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
        {state.routes.map((route, i) => {
          const on = state.index === i;
          const press = () => {
            const event = emitter.emit({
              type: 'tabPress',
              target: route.key,
              canPreventDefault: true,
            });
            if (!on && !event.defaultPrevented) navigateToTab(route.key);
          };
          return (
            <Pressable
              // Not route.key: that changes when a tab loads, and a tap under way would be lost.
              key={route.name}
              accessibilityRole="tab"
              accessibilityState={{ selected: on }}
              onPress={press}
              style={({ pressed }) => [s.tab, on && s.on, pressed && !on && s.pressed]}
            >
              {on ? <View style={s.mark} /> : null}
              <Icon
                name={ICONS[route.name][on ? 1 : 0]}
                size={20}
                color={on ? LOOK.onTile : LOOK.ink}
              />
              <T kind="label" color={on ? LOOK.onTile : LOOK.ink} style={s.name} numberOfLines={1}>
                {descriptors[route.key].options.title}
              </T>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const make = (_: Colors) => ({
  wrap: { position: 'absolute', left: 10, right: 10, gap: GAP } as ViewStyle,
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
    gap: 6,
    height: BAR,
    padding: 6,
    borderWidth: 1,
    borderColor: LOOK.edge,
    backgroundColor: LOOK.gold,
  } as ViewStyle,
  back: { position: 'absolute', left: 0, top: 0, right: 0, bottom: 0 } as ViewStyle,
  tab: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
    borderRadius: 14,
  } as ViewStyle,
  on: { backgroundColor: LOOK.tile } as ViewStyle,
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
