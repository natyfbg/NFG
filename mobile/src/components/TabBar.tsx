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
  history: 'clock-history',
};

/** Five places, and the workout in progress on top of them so it's one tap from anywhere. */
export function TabBar({ state, descriptors, emitter, navigateToTab }: BottomTabBarProps) {
  const s = useStyles(make);
  const { c } = useTheme();
  const edge = useSafeAreaInsets();
  const router = useRouter();
  const { workout } = useWorkout();
  return (
    <View style={[s.wrap, { paddingBottom: Math.max(edge.bottom, 10) }]}>
      {workout ? (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`Resume ${workout.title}`}
          onPress={() => router.push('/train')}
          style={s.resume}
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
      <View style={s.bar} accessibilityRole="tablist">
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
  wrap: {
    backgroundColor: c.surface,
    borderTopWidth: 1,
    borderTopColor: c.border,
  } as ViewStyle,
  resume: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    minHeight: 48,
    marginHorizontal: 12,
    marginTop: 10,
    paddingHorizontal: 14,
    borderRadius: radius.md,
    backgroundColor: c.gold,
  } as ViewStyle,
  bar: { flexDirection: 'row', paddingTop: 8 } as ViewStyle,
  tab: { flex: 1, alignItems: 'center', gap: 3, minHeight: 50 } as ViewStyle,
  pill: {
    width: 56,
    height: 30,
    borderRadius: radius.pill,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
  name: { fontSize: 12, lineHeight: 16 },
});
