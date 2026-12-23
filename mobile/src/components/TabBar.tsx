import { useRouter } from 'expo-router';
import type { BottomTabBarProps } from 'expo-router/js-tabs';
import { Pressable, View, ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { IconName } from '@/art/icons';
import { Colors, radius, useStyles, useTheme } from '@/lib/theme';
import { useWorkout } from '@/lib/workout';

import { Icon } from './Icon';
import { T } from './ui';

const ICONS: Record<string, IconName> = {
  index: 'house-door-fill',
  exercises: 'grid-fill',
  programs: 'calendar-week-fill',
  food: 'egg-fried',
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
export function TabBar({ state, descriptors, emitter, navigateToTab }: BottomTabBarProps) {
  const s = useStyles(make);
  const { c } = useTheme();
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
          <Icon name="stopwatch" size={18} color={c.onGold} />
          <T kind="strong" color={c.onGold} numberOfLines={1} style={{ flex: 1 }}>
            {workout.title}
          </T>
          <T kind="label" color={c.onGold}>
            {workout.progress.done} of {workout.progress.total} sets
          </T>
          <Icon name="chevron-right" size={14} color={c.onGold} />
        </Pressable>
      ) : null}
      <View style={[s.float, s.bar]} accessibilityRole="tablist">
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
              key={route.key}
              accessibilityRole="tab"
              accessibilityState={{ selected: on }}
              onPress={press}
              style={s.tab}
            >
              <View style={[s.pill, on && { backgroundColor: c.gold }]}>
                <Icon name={ICONS[route.name]} size={20} color={on ? c.onGold : c.muted} />
              </View>
              <T kind="label" color={on ? c.text : c.muted} style={s.name} numberOfLines={1}>
                {descriptors[route.key].options.title}
              </T>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const make = (c: Colors) => ({
  wrap: { position: 'absolute', left: 12, right: 12, gap: GAP } as ViewStyle,
  float: {
    borderRadius: radius.lg + 2,
    boxShadow: '0 6px 20px rgba(0,0,0,.22)',
  } as ViewStyle,
  resume: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    height: RESUME,
    paddingHorizontal: 16,
    backgroundColor: c.gold,
  } as ViewStyle,
  bar: {
    flexDirection: 'row',
    height: BAR,
    paddingHorizontal: 6,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  tab: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 2 } as ViewStyle,
  pill: {
    width: 56,
    height: 28,
    borderRadius: radius.pill,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
  name: { fontSize: 12, lineHeight: 16 },
});
